#!/usr/bin/env python3
"""Acquire frozen Grype inputs, then evaluate retained SBOMs without a network.

Acquisition is connected. Evaluation requires an isolated Linux network
namespace, checks every retained input, and never refreshes it. Historical
replay preserves the original assessment time and cannot claim current exposure.
Raw evidence is private by default; this CLI publishes no alert or SARIF.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import selectors
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import urlsplit
import urllib.request

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import grype_scan as grype
import security_tooling as tooling

PROFILE = Path(__file__).resolve().parents[1] / "profiles/dependency-scanners.json"
DATABASE_ORIGIN = "https://grype.anchore.io/databases/v6/"
MAX_JSON = 1024 * 1024
SHA = re.compile(r"[0-9a-f]{64}")
FILES = {"grype.tar.gz", "database.archive", "installed-cache.tar.zst", "database-list.json",
         "database-status.json", "grype-version.json"}
CACHE_FILES = {"6/vulnerability.db", "6/import.json"}
CONFIG = ("check-for-app-update: false\nexternal-sources:\n  enable: false\n"
          "only-fixed: false\nonly-notfixed: false\nignore: []\n"
          "db:\n  auto-update: false\n  validate-age: false\n"
          "  validate-by-hash-on-start: true\n  require-update-check: false\n"
          "  update-url: https://grype.anchore.io/databases\n")


class SnapshotError(ValueError):
    """Fixed diagnostic codes; no raw scanner or inventory text in summaries."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise SnapshotError(code)


def _path(path: Path) -> Path:
    path = Path(os.path.abspath(path))
    require(len(str(path)) <= 4096 and all(ord(char) >= 32 and ord(char) != 127 for char in str(path)), "invalid_path")
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink_in_path")
    return path


def file_identity(path: Path, limit: int) -> dict:
    path = _path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit,
                "invalid_input_size_or_type")
        digest, size = hashlib.sha256(), 0
        while block := stream.read(min(1024 * 1024, limit + 1 - size)):
            size += len(block)
            require(size <= limit, "input_size_limit")
            digest.update(block)
        require(size == info.st_size, "input_changed")
    return {"sha256": digest.hexdigest(), "size": size}


def _pairs(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _constant(_: str) -> None:
    raise SnapshotError("nonfinite_json_value")


def read_bytes(path: Path, limit: int) -> bytes:
    path = _path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit,
                "invalid_input_size_or_type")
        raw = stream.read(limit + 1)
    require(len(raw) == info.st_size and len(raw) <= limit, "input_changed_or_oversized")
    return raw


def parse_json(raw: bytes):
    try:
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise SnapshotError("invalid_json") from None


def read_json(path: Path, limit: int = MAX_JSON):
    return parse_json(read_bytes(path, limit))


def bound_json(path: Path, expected: dict, limit: int = MAX_JSON):
    raw = read_bytes(path, limit)
    require({"size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == expected, "json_digest_mismatch")
    return parse_json(raw)


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write_json(path: Path, value: object) -> None:
    with path.open("xb") as stream:
        stream.write(canonical(value))


def load_profile() -> dict:
    profile = read_json(PROFILE)
    require(type(profile) is dict and type(profile.get("schema_version")) is int and profile["schema_version"] == 1
            and profile.get("platform") == "linux-x86_64"
            and profile.get("max_database_age_hours") == grype.MAX_DB_AGE_HOURS
            and profile.get("built_inventory_owner") == "grype"
            and profile.get("source_owners") == {"pypi": "pip-audit", "npm": "npm-audit", "cargo": "cargo-audit"}
            and profile.get("vex_suppression") is False and profile.get("sarif_upload") is False
            and profile.get("reachability") == "unknown"
            and profile.get("osv", {}).get("activation") == "held", "invalid_profile")
    limits = profile.get("limits")
    ceilings = {"database_archive_bytes": 512 * 1024**2, "database_expanded_bytes": 4 * 1024**3,
                "installed_archive_bytes": 768 * 1024**2, "snapshot_bytes": 1536 * 1024**2,
                "working_disk_bytes": 8 * 1024**3, "sbom_bytes": 16 * 1024**2,
                "report_bytes": 32 * 1024**2, "native_seconds": 180, "download_seconds": 120}
    require(type(limits) is dict and set(limits) == set(ceilings)
            and all(type(limits[k]) is int and 0 < limits[k] <= ceiling for k, ceiling in ceilings.items()),
            "invalid_limits")
    require(limits["download_seconds"] == tooling.DOWNLOAD_TIMEOUT_SECONDS, "download_deadline_mismatch")
    require(type(profile.get("grype_archive_size")) is int and 0 < profile["grype_archive_size"] < 128 * 1024**2
            and type(profile.get("grype_binary_size")) is int and 0 < profile["grype_binary_size"] < 128 * 1024**2
            and isinstance(profile.get("grype_binary_sha256"), str)
            and SHA.fullmatch(profile["grype_binary_sha256"]) is not None, "invalid_tool_pin")
    return profile


def timestamp(value: object) -> dt.datetime:
    require(isinstance(value, str) and len(value) <= 40, "invalid_timestamp")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise SnapshotError("invalid_timestamp") from None
    require(parsed.tzinfo is not None and parsed.utcoffset() == dt.timedelta(), "timestamp_requires_utc")
    return parsed


def freshness(status: dict, acquired_at: str, purpose: str, *, as_of: str | None = None,
              now: dt.datetime | None = None) -> dict:
    require(purpose in {"current", "replay"}, "invalid_purpose")
    now = now or dt.datetime.now(dt.timezone.utc)
    require((purpose == "current" and as_of is None) or (purpose == "replay" and as_of is not None),
            "assessment_time_boundary")
    assessed = now if purpose == "current" else timestamp(as_of)
    acquired = timestamp(acquired_at)
    require(acquired <= assessed and assessed <= now, "assessment_precedes_acquisition_or_is_future")
    try:
        age = grype.validate_database(status, assessed)
    except (ValueError, TypeError, AttributeError):
        raise SnapshotError("invalid_or_stale_database") from None
    return {"purpose": purpose, "assessed_at": assessed.isoformat(), "database_age_hours": age,
            "current_exposure": purpose == "current"}


def select_database(rows: object) -> dict:
    require(type(rows) is list and len(rows) == 1 and type(rows[0]) is dict, "ambiguous_database_listing")
    row = rows[0]
    require(set(row) == {"status", "schemaVersion", "built", "path", "checksum"}
            and row["status"] == "active" and isinstance(row["schemaVersion"], str)
            and re.fullmatch(r"v6\.1\.\d{1,3}", row["schemaVersion"]) is not None, "unsupported_database_listing")
    timestamp(row["built"])
    name, checksum = row["path"], row["checksum"]
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:T+-]{0,190}\.tar\.(?:gz|zst)", name) is not None,
            "invalid_database_archive_path")
    require(isinstance(checksum, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", checksum) is not None,
            "invalid_database_checksum")
    return {"url": DATABASE_ORIGIN + name, "sha256": checksum[7:], "built": row["built"],
            "schema_version": row["schemaVersion"]}


def new_directory(path: Path, *, protected: tuple[Path, ...] = ()) -> Path:
    path = _path(path)
    require(not path.exists(), "output_already_exists")
    sources = {Path(__file__).resolve().parents[1], *(_path(root) for root in protected)}
    current = Path.cwd()
    for parent in (current, *current.parents):
        if (parent / ".git").exists():
            sources.add(parent)
            break
    if os.environ.get("GITHUB_WORKSPACE"):
        sources.add(_path(Path(os.environ["GITHUB_WORKSPACE"])))
    require(not any(path.is_relative_to(source) for source in sources), "output_inside_source_checkout")
    path.mkdir(parents=True, mode=0o700)
    return path


def _platform() -> None:
    require(platform.system() == "Linux" and platform.machine() in {"x86_64", "amd64"}, "unsupported_platform")


def network_isolated() -> bool:
    devices = Path("/proc/net/dev").read_text().splitlines()[2:]
    interfaces = {line.split(":", 1)[0].strip() for line in devices if ":" in line}
    routes = Path("/proc/net/route").read_text().splitlines()[1:]
    return interfaces <= {"lo"} and not any(line.strip() for line in routes)


def _environment(work: Path, cache: Path, *, connected: bool = False) -> dict:
    home = work / "home"
    home.mkdir(exist_ok=True, mode=0o700)
    environment = {"PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_CONFIG_HOME": str(home),
                   "XDG_CACHE_HOME": str(home), "GRYPE_DB_CACHE_DIR": str(cache), "LANG": "C.UTF-8", "TZ": "UTC",
                   "TMPDIR": str(work)}
    if connected:
        for key in ("SSL_CERT_FILE", "SSL_CERT_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
                    "http_proxy", "https_proxy", "no_proxy"):
            if key in os.environ:
                environment[key] = os.environ[key]
    return environment


class Resources:
    """Sample regular-file storage at stage boundaries and during native calls."""

    def __init__(self, paths: list[Path], limit: int):
        self.paths, self.limit, self.peak = paths, limit, 0

    def observe(self) -> None:
        total, count = 0, 0
        for root in self.paths:
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_symlink() or not path.is_file():
                    continue
                count += 1
                require(count <= 1000, "resource_file_limit")
                try:
                    total += path.stat().st_size
                except FileNotFoundError:
                    continue
        self.peak = max(self.peak, total)
        require(total <= self.limit, "working_disk_limit")

    def receipt(self) -> dict:
        return {"sampled_peak_file_bytes": self.peak,
                "peak_parent_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "peak_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                "memory_scope": "wrapper and largest sequential child; not aggregate runner memory",
                "disk_scope": "apparent regular-file bytes at stage boundaries and native-loop samples; not total runner disk"}


def _run(command: list[str], output: Path, work: Path, environment: dict, profile: dict,
         observation: Resources | None = None) -> int:
    """Bound both native streams and elapsed time; retain original bytes privately."""
    deadline = time.monotonic() + profile["limits"]["native_seconds"]
    limits = {"out": profile["limits"]["report_bytes"], "err": MAX_JSON}
    counts = {"out": 0, "err": 0}
    with output.open("xb") as out, output.with_suffix(output.suffix + ".stderr").open("xb") as err:
        with subprocess.Popen(command, cwd=work, env=environment, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                with selectors.DefaultSelector() as ready:
                    ready.register(process.stdout, selectors.EVENT_READ, ("out", out))
                    ready.register(process.stderr, selectors.EVENT_READ, ("err", err))
                    while ready.get_map():
                        if observation is not None:
                            observation.observe()
                        remaining = deadline - time.monotonic()
                        require(remaining > 0, "native_timeout")
                        for key, _ in ready.select(min(remaining, 1)):
                            name, stream = key.data
                            chunk = os.read(key.fileobj.fileno(), 65536)
                            if not chunk:
                                ready.unregister(key.fileobj)
                                continue
                            counts[name] += len(chunk)
                            require(counts[name] <= limits[name], "native_output_limit")
                            stream.write(chunk)
                    return process.wait(timeout=max(0.01, deadline - time.monotonic()))
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait()


def _extract_tool(archive: Path, target: Path, profile: dict) -> None:
    require(file_identity(archive, 128 * 1024**2) == {
        "size": profile["grype_archive_size"], "sha256": grype.TOOLS["grype"]["amd64"]}, "tool_archive_mismatch")
    record = {"asset": {"format": "tar.gz", "member": "grype"},
              "executable": {"size": profile["grype_binary_size"], "sha256": profile["grype_binary_sha256"]}}
    tooling._extract(archive, record, target)
    target.chmod(0o700)


class _DatabaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        _database_url(newurl)
        return super().redirect_request(request, fp, code, message, headers, newurl)


def _database_url(url: str) -> None:
    parsed = urlsplit(url)
    require(parsed.scheme == "https" and parsed.netloc == "grype.anchore.io"
            and parsed.path.startswith("/databases/v6/") and not parsed.query and not parsed.fragment,
            "unexpected_database_origin")


def _download_database(selected: dict, destination: Path, profile: dict) -> None:
    _database_url(selected["url"])
    limit = profile["limits"]["database_archive_bytes"]
    digest, size = hashlib.sha256(), 0
    with tooling._download_deadline():
        opener = urllib.request.build_opener(_DatabaseRedirect())
        request = urllib.request.Request(selected["url"], headers={"User-Agent": "repository-standards-snapshot/1"})
        with opener.open(request, timeout=30) as response, destination.open("xb") as output:
            _database_url(response.geturl())
            while block := response.read(min(1024 * 1024, limit + 1 - size)):
                size += len(block)
                require(size <= limit, "database_download_limit")
                digest.update(block)
                output.write(block)
    require(size > 0 and digest.hexdigest() == selected["sha256"], "database_archive_mismatch")


def _check_database_archive(path: Path, profile: dict) -> None:
    total, members = 0, []
    with tarfile.open(path, "r|*") as archive:
        for member in archive:
            total += member.size
            members.append(member.name)
            require(len(members) <= 4 and member.isfile()
                    and member.name in {"vulnerability.db", "metadata.json"}
                    and members.count(member.name) == 1
                    and total <= profile["limits"]["database_expanded_bytes"], "database_archive_layout")
    require("vulnerability.db" in members, "missing_database_member")


def _snapshot_files(root: Path) -> set[str]:
    result = set()
    for path in root.rglob("*"):
        _path(path)
        if path.is_dir():
            raise SnapshotError("unexpected_snapshot_directory")
        else:
            result.add(path.relative_to(root).as_posix())
    return result


def validate_snapshot(root: Path, expected_sha256: str) -> dict:
    root = _path(root)
    require(isinstance(expected_sha256, str) and SHA.fullmatch(expected_sha256) is not None, "invalid_snapshot_digest")
    raw = read_bytes(root / "snapshot.json", MAX_JSON)
    require(hashlib.sha256(raw).hexdigest() == expected_sha256, "snapshot_digest_mismatch")
    value = parse_json(raw)
    require(type(value) is dict and set(value) == {"schema_version", "tool", "platform", "acquired_at",
            "profile_sha256", "config_sha256", "database", "files", "installed", "retained_bytes"}
            and type(value["schema_version"]) is int and value["schema_version"] == 1
            and value["tool"] == {"name": "grype", "version": grype.TOOLS["grype"]["version"]}
            and value["platform"] == "linux-x86_64", "invalid_snapshot")
    timestamp(value["acquired_at"])
    profile = load_profile()
    require(value["profile_sha256"] == file_identity(PROFILE, MAX_JSON)["sha256"]
            and value["config_sha256"] == hashlib.sha256(CONFIG.encode()).hexdigest(), "snapshot_policy_mismatch")
    require(type(value["files"]) is dict and set(value["files"]) == FILES
            and _snapshot_files(root) == FILES | {"snapshot.json"}, "snapshot_file_set")
    total = 0
    file_limits = {name: MAX_JSON for name in FILES}
    file_limits.update({"grype.tar.gz": profile["grype_archive_size"],
                        "database.archive": profile["limits"]["database_archive_bytes"],
                        "installed-cache.tar.zst": profile["limits"]["installed_archive_bytes"]})
    for name in sorted(FILES):
        expected = value["files"][name]
        require(type(expected) is dict and set(expected) == {"sha256", "size"}
                and isinstance(expected["sha256"], str) and SHA.fullmatch(expected["sha256"]) is not None
                and type(expected["size"]) is int and 0 < expected["size"] <= file_limits[name],
                "invalid_snapshot_file_identity")
        total += expected["size"]
        require(total <= profile["limits"]["snapshot_bytes"], "snapshot_size_limit")
        require(file_identity(root / name, expected["size"]) == expected, "snapshot_file_mismatch")
    require(type(value["retained_bytes"]) is int and value["retained_bytes"] == total, "snapshot_size_mismatch")
    installed = value["installed"]
    require(type(installed) is dict and set(installed) == CACHE_FILES, "installed_cache_file_set")
    for record in installed.values():
        require(type(record) is dict and set(record) == {"size", "sha256"}
                and type(record["size"]) is int and 0 < record["size"] <= profile["limits"]["database_expanded_bytes"]
                and isinstance(record["sha256"], str) and SHA.fullmatch(record["sha256"]) is not None,
                "installed_cache_identity")
    require(sum(item["size"] for item in installed.values()) <= profile["limits"]["database_expanded_bytes"], "cache_size_limit")
    selected = select_database(bound_json(root / "database-list.json", value["files"]["database-list.json"]))
    require(value["database"] == selected and value["files"]["database.archive"]["sha256"] == selected["sha256"]
            and value["files"]["grype.tar.gz"] == {"size": profile["grype_archive_size"],
                                                   "sha256": grype.TOOLS["grype"]["amd64"]}, "snapshot_origin_mismatch")
    status = bound_json(root / "database-status.json", value["files"]["database-status.json"])
    require(status.get("valid") is True and not status.get("error")
            and status.get("schemaVersion") == selected["schema_version"]
            and timestamp(status.get("built")) == timestamp(selected["built"]), "snapshot_status_mismatch")
    return value


def _pack_cache(cache: Path, archive_path: Path, profile: dict) -> dict:
    records = {name: file_identity(cache / name, profile["limits"]["database_expanded_bytes"]) for name in sorted(CACHE_FILES)}
    require(sum(item["size"] for item in records.values()) <= profile["limits"]["database_expanded_bytes"], "cache_size_limit")
    with tarfile.open(archive_path, "w|zst", format=tarfile.USTAR_FORMAT) as archive:
        for name, record in records.items():
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = record["size"], 0o400, 0
            with (cache / name).open("rb") as source:
                archive.addfile(member, source)
    file_identity(archive_path, profile["limits"]["installed_archive_bytes"])
    return records


def _unpack_cache(archive_path: Path, cache: Path, records: dict, profile: dict) -> None:
    seen = set()
    (cache / "6").mkdir(parents=True, mode=0o700)
    with tarfile.open(archive_path, "r|zst") as archive:
        for member in archive:
            require(member.name in CACHE_FILES and member.name not in seen and member.isfile()
                    and member.size == records[member.name]["size"], "installed_archive_layout")
            seen.add(member.name)
            source = archive.extractfile(member)
            require(source is not None, "installed_archive_member")
            with source, (cache / member.name).open("xb") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
            require(file_identity(cache / member.name, profile["limits"]["database_expanded_bytes"]) == records[member.name],
                    "installed_cache_mismatch")
            (cache / member.name).chmod(0o400)
    require(seen == CACHE_FILES, "incomplete_installed_cache")


@contextmanager
def acquisition_workspace(output: Path):
    """Keep bounded native diagnostics on failure; incomplete inputs never validate."""
    with tempfile.TemporaryDirectory(prefix="grype-acquire-", dir=output.parent) as temporary:
        work = Path(temporary)
        try:
            yield work
        except (Exception, KeyboardInterrupt) as error:
            failed = output / "failure-diagnostics"
            failed.mkdir(mode=0o700)
            names = {"grype-version.json", "database-list.json", "database-status.json", "import.log"}
            for name in sorted(names | {name + ".stderr" for name in names}):
                path = work / name
                if path.is_file() and not path.is_symlink() and path.stat().st_size <= 32 * 1024**2:
                    shutil.copyfile(path, failed / name)
            write_json(failed / "failure.json", {
                "execution": "error", "error_code": str(error) if isinstance(error, SnapshotError) else "acquisition_failed",
                "snapshot_accepted": False,
            })
            raise


def acquire(output: Path) -> dict:
    _platform()
    profile = load_profile()
    output = new_directory(output)
    started = time.monotonic()
    with acquisition_workspace(output) as work:
        observation = Resources([output, work], profile["limits"]["working_disk_bytes"])
        binary, config = work / "grype", work / "grype.yaml"
        config.write_text(CONFIG)
        archive = output / "grype.tar.gz"
        pin = grype.TOOLS["grype"]
        tooling._download({"url": f"https://github.com/anchore/grype/releases/download/v{pin['version']}/grype_{pin['version']}_linux_amd64.tar.gz",
                           "size": profile["grype_archive_size"], "sha256": pin["amd64"]}, archive)
        _extract_tool(archive, binary, profile)
        cache = work / "cache"
        environment = _environment(work, cache, connected=True)
        for arguments, name in ((["version", "-o", "json"], "grype-version.json"),
                                (["db", "list", "-o", "json", "--config", str(config)], "database-list.json")):
            require(_run([str(binary), *arguments], work / name, work, environment, profile, observation) == 0, "native_acquisition_failed")
            shutil.copyfile(work / name, output / name)
        require(read_json(output / "grype-version.json").get("version") == pin["version"], "native_version_mismatch")
        selected = select_database(read_json(output / "database-list.json"))
        _download_database(selected, output / "database.archive", profile)
        observation.observe()
        _check_database_archive(output / "database.archive", profile)
        require(_run([str(binary), "db", "import", str(output / "database.archive"), "--config", str(config)],
                     work / "import.log", work, environment, profile, observation) == 0, "database_import_failed")
        require(_run([str(binary), "db", "status", "-o", "json", "--config", str(config)],
                     work / "database-status.json", work, environment, profile, observation) == 0, "database_status_failed")
        status = read_json(work / "database-status.json")
        require(_path(Path(status.get("path", ""))) == cache / "6/vulnerability.db", "unexpected_database_path")
        observed = dt.datetime.now(dt.timezone.utc)
        freshness(status, observed.isoformat(), "current", now=observed)
        shutil.copyfile(work / "database-status.json", output / "database-status.json")
        installed = _pack_cache(cache, output / "installed-cache.tar.zst", profile)
        observation.observe()
    files = {name: file_identity(output / name, profile["limits"]["database_expanded_bytes"]) for name in sorted(FILES)}
    manifest = {"schema_version": 1, "tool": {"name": "grype", "version": pin["version"]},
                "platform": "linux-x86_64", "acquired_at": observed.isoformat(), "database": selected,
                "profile_sha256": file_identity(PROFILE, MAX_JSON)["sha256"],
                "config_sha256": hashlib.sha256(CONFIG.encode()).hexdigest(), "files": files, "installed": installed,
                "retained_bytes": sum(item["size"] for item in files.values())}
    write_json(output / "snapshot.json", manifest)
    digest = file_identity(output / "snapshot.json", MAX_JSON)["sha256"]
    validate_snapshot(output, digest)
    return {"snapshot_sha256": digest, "retained_bytes": manifest["retained_bytes"], **observation.receipt(),
            "elapsed_seconds": round(time.monotonic() - started, 3)}


def normalized_findings(report: dict) -> dict:
    require(type(report) is dict and type(report.get("matches")) is list and not report.get("ignoredMatches"),
            "invalid_or_suppressed_native_results")
    return {"matches": sorted(report["matches"], key=canonical), "ignoredMatches": []}


def verify_policy_receipt(receipt: dict, report: dict, expected: dict) -> dict:
    require(type(receipt) is dict and type(receipt.get("schema_version")) is int and receipt["schema_version"] == 1
            and receipt.get("execution") == "completed"
            and all(receipt.get(key) == value for key, value in expected.items()), "evaluation_receipt_mismatch")
    policy = grype.evaluate(report, receipt["scanner_exit_code"], receipt["severity_cutoff"], receipt["mode"])
    require(all(receipt.get(key) == value for key, value in policy.items()), "native_policy_receipt_mismatch")
    return policy


def action_result(output: Path, observed_exit: int, expected: dict) -> tuple[int, dict]:
    """Classify this action invocation; startup errors cannot become finding exits."""
    try:
        require(type(observed_exit) is int and observed_exit in (0, 1), "action_execution_failed")
        output = _path(output)
        raw = read_bytes(output / "policy.json", MAX_JSON)
        receipt = parse_json(raw)
        report = read_json(output / "report.json", load_profile()["limits"]["report_bytes"])
        policy = verify_policy_receipt(receipt, report, expected)
        require(file_identity(output / "report.json", load_profile()["limits"]["report_bytes"])["sha256"] == receipt["report_sha256"],
                "native_report_digest_mismatch")
        gate = 1 if policy["outcome"] == "blocked" else 0
        require(observed_exit == gate, "action_exit_receipt_mismatch")
        return gate, {"exit-code": str(gate), "evidence-directory": str(output),
                      "receipt-sha256": hashlib.sha256(raw).hexdigest()}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return 2, {"exit-code": "2"}


def replay_assessment(path: Path, digest: str, bindings: dict, status: dict, acquired_at: str, *,
                      as_of: str | None = None, now: dt.datetime | None = None) -> tuple[dict, dict]:
    require(isinstance(digest, str) and SHA.fullmatch(digest) is not None, "original_receipt_digest_required")
    raw = read_bytes(path, MAX_JSON)
    require(hashlib.sha256(raw).hexdigest() == digest, "original_receipt_digest_mismatch")
    original = parse_json(raw)
    require(type(original) is dict and type(original.get("schema_version")) is int and original["schema_version"] == 1
            and original.get("execution") == "completed" and original.get("purpose") == "current"
            and original.get("current_exposure") is True and original.get("release_authorized") is False
            and original.get("outcome") in {"pass", "findings", "blocked"}
            and all(original.get(key) == value for key, value in bindings.items()), "original_receipt_binding_mismatch")
    require(isinstance(original.get("normalized_results_sha256"), str)
            and SHA.fullmatch(original["normalized_results_sha256"]) is not None
            and (as_of is None or as_of == original.get("assessed_at")), "original_result_or_time_mismatch")
    assessment = freshness(status, acquired_at, "replay", as_of=original.get("assessed_at"), now=now)
    return original, assessment


def evaluate(root: Path, expected_sha256: str, sbom: Path, output: Path, *, source_sha: str,
             scope: str, purpose: str = "current", as_of: str | None = None,
             mode: str = "advisory", cutoff: str = "critical", go_main_module: str = "",
             replay_receipt: Path | None = None, replay_receipt_sha256: str | None = None) -> dict:
    _platform()
    root, sbom, output = _path(root), _path(sbom), _path(output)
    require(not output.is_relative_to(root) and not root.is_relative_to(output), "input_output_overlap")
    protected = [root]
    if replay_receipt is not None:
        protected.append(_path(replay_receipt).parent)
    for parent in sbom.parents:
        if (parent / ".git").exists():
            # A shared outer workspace may itself be tracked; only the caller's
            # source checkout is protected here, not unrelated sibling artifacts.
            if parent == Path.cwd() or (parent / "AGENTS.md").exists():
                protected.append(parent)
            break
    output = new_directory(output, protected=tuple(protected))
    started = time.monotonic()
    receipt = {"schema_version": 1, "execution": "error", "outcome": "error",
               "release_authorized": False, "artifact_binding_verified": False,
               "reachability": "unknown", "inventory_completeness": "unknown"}
    observation = None
    try:
        require(network_isolated(), "network_namespace_required")
        require(isinstance(source_sha, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", source_sha) is not None
                and bool(source_sha.strip("0")), "invalid_source_commit")
        require(scope in {"built-inventory", "qualification-fixture"} and mode in {"advisory", "enforce"}
                and cutoff in grype.SEVERITIES[1:], "invalid_evaluation_scope")
        profile = load_profile()
        manifest = validate_snapshot(root, expected_sha256)
        raw = read_bytes(sbom, profile["limits"]["sbom_bytes"])
        identity = {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)}
        with (output / "input.sbom.json").open("xb") as retained:
            retained.write(raw)
        (output / "input.sbom.json").chmod(0o400)
        inventory = grype.inventory_summary(parse_json(raw), go_main_module)
        del raw
        bindings = {"source_sha": source_sha, "inventory_scope": scope, "inventory_sha256": identity["sha256"],
                    "snapshot_sha256": expected_sha256, "database_sha256": manifest["installed"]["6/vulnerability.db"]["sha256"],
                    "config_sha256": manifest["config_sha256"], "profile_sha256": manifest["profile_sha256"],
                    "tool": manifest["tool"], "tool_sha256": profile["grype_binary_sha256"], "severity_cutoff": cutoff,
                    "grype_policy_sha256": file_identity(Path(grype.__file__), MAX_JSON)["sha256"]}
        status = {"built": manifest["database"]["built"], "valid": True}
        original = None
        if purpose == "replay":
            require(replay_receipt is not None and replay_receipt_sha256 is not None, "original_receipt_required")
            original, assessment = replay_assessment(replay_receipt, replay_receipt_sha256, bindings, status,
                                                     manifest["acquired_at"], as_of=as_of)
            receipt["replay_of_receipt_sha256"] = replay_receipt_sha256
        else:
            require(replay_receipt is None and replay_receipt_sha256 is None, "unexpected_original_receipt")
            assessment = freshness(status, manifest["acquired_at"], purpose, as_of=as_of)
        receipt.update({**bindings, **inventory, **assessment, "mode": mode, "network_isolated": True,
                        "producer_sha256": file_identity(Path(__file__), MAX_JSON)["sha256"],
                        "retained_snapshot_bytes": manifest["retained_bytes"]})
        with tempfile.TemporaryDirectory(prefix="grype-evaluate-", dir=output.parent) as temporary:
            work = Path(temporary)
            observation = Resources([root, output, work], profile["limits"]["working_disk_bytes"])
            binary, config, cache = work / "grype", work / "grype.yaml", work / "cache"
            _extract_tool(root / "grype.tar.gz", binary, profile)
            _unpack_cache(root / "installed-cache.tar.zst", cache, manifest["installed"], profile)
            observation.observe()
            config.write_text(CONFIG)
            environment = _environment(work, cache)
            require(_run([str(binary), "db", "status", "-o", "json", "--config", str(config)],
                         output / "database-status.json", work, environment, profile, observation) == 0, "database_status_failed")
            status = read_json(output / "database-status.json")
            require(status.get("valid") is True and not status.get("error")
                    and status.get("schemaVersion") == manifest["database"]["schema_version"]
                    and timestamp(status.get("built")) == timestamp(manifest["database"]["built"]), "database_status_mismatch")
            code = _run([str(binary), "sbom:" + str(output / "input.sbom.json"), "--config", str(config),
                         "--fail-on", cutoff, "--output", "json"], output / "report.json", work, environment, profile, observation)
            receipt["scanner_exit_code"] = code
            report = read_json(output / "report.json", profile["limits"]["report_bytes"])
            require(report.get("descriptor", {}).get("version") == grype.TOOLS["grype"]["version"], "report_version_mismatch")
            receipt.update(grype.evaluate(report, code, cutoff, mode))
            require(file_identity(output / "input.sbom.json", profile["limits"]["sbom_bytes"]) == identity, "inventory_changed")
            for name in CACHE_FILES:
                require(file_identity(cache / name, profile["limits"]["database_expanded_bytes"]) == manifest["installed"][name],
                        "database_changed_during_evaluation")
            normalized = {"snapshot_sha256": expected_sha256, "inventory_sha256": identity["sha256"],
                          "config_sha256": manifest["config_sha256"], **normalized_findings(report)}
            write_json(output / "normalized-results.json", normalized)
            receipt["normalized_results_sha256"] = file_identity(output / "normalized-results.json", profile["limits"]["report_bytes"])["sha256"]
            receipt["report_sha256"] = file_identity(output / "report.json", profile["limits"]["report_bytes"])["sha256"]
            if original is not None:
                require(receipt["normalized_results_sha256"] == original["normalized_results_sha256"], "original_result_not_reproduced")
                receipt["original_result_reproduced"] = True
            observation.observe()
            receipt["execution"] = "completed"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, tarfile.TarError, subprocess.SubprocessError) as error:
        receipt["execution"], receipt["outcome"] = "error", "error"
        receipt["error_code"] = str(error) if isinstance(error, SnapshotError) else "invalid_native_or_input"
    receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
    if observation is not None:
        receipt.update(observation.receipt())
    write_json(output / "policy.json", receipt)
    return receipt


def main() -> int:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    acquisition = sub.add_parser("acquire")
    acquisition.add_argument("--output", type=Path, required=True)
    evaluation = sub.add_parser("evaluate")
    evaluation.add_argument("--snapshot", type=Path, required=True)
    evaluation.add_argument("--snapshot-sha256", required=True)
    evaluation.add_argument("--sbom", type=Path, required=True)
    evaluation.add_argument("--output", type=Path, required=True)
    evaluation.add_argument("--source-sha", required=True)
    evaluation.add_argument("--scope", choices=("built-inventory", "qualification-fixture"), required=True)
    evaluation.add_argument("--purpose", choices=("current", "replay"), default="current")
    evaluation.add_argument("--as-of")
    evaluation.add_argument("--replay-receipt", type=Path)
    evaluation.add_argument("--replay-receipt-sha256")
    evaluation.add_argument("--mode", choices=("advisory", "enforce"), default="advisory")
    evaluation.add_argument("--cutoff", choices=grype.SEVERITIES[1:], default="critical")
    evaluation.add_argument("--go-main-module", default="")
    action = sub.add_parser("action-result")
    action.add_argument("--output", type=Path, required=True)
    action.add_argument("--exit-code", type=int, required=True)
    action.add_argument("--source-sha", required=True)
    action.add_argument("--snapshot-sha256", required=True)
    action.add_argument("--scope", required=True)
    action.add_argument("--purpose", required=True)
    action.add_argument("--mode", required=True)
    action.add_argument("--cutoff", required=True)
    args = parser.parse_args()
    try:
        if args.command == "action-result":
            gate, values = action_result(args.output, args.exit_code, {
                "source_sha": args.source_sha, "snapshot_sha256": args.snapshot_sha256,
                "inventory_scope": args.scope, "purpose": args.purpose, "mode": args.mode, "severity_cutoff": args.cutoff,
            })
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                    for name, value in values.items():
                        stream.write(f"{name}={value}\n")
            print(json.dumps({"exit_code": gate}))
            return gate
        if args.command == "acquire":
            result = acquire(args.output)
        else:
            result = evaluate(args.snapshot, args.snapshot_sha256, args.sbom, args.output, source_sha=args.source_sha,
                              scope=args.scope, purpose=args.purpose, as_of=args.as_of, mode=args.mode,
                              cutoff=args.cutoff, go_main_module=args.go_main_module,
                              replay_receipt=args.replay_receipt, replay_receipt_sha256=args.replay_receipt_sha256)
        summary = result if args.command == "acquire" else {key: result[key] for key in (
            "snapshot_sha256", "execution", "outcome", "matches", "error_code",
            "blocking_matches", "current_exposure", "elapsed_seconds") if key in result}
        print(json.dumps(summary, sort_keys=True))
        return 2 if result.get("execution") == "error" else 1 if result.get("outcome") == "blocked" else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, tarfile.TarError, subprocess.SubprocessError) as error:
        code = str(error) if isinstance(error, SnapshotError) else "snapshot_operation_failed"
        print(json.dumps({"execution": "error", "error_code": code}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
