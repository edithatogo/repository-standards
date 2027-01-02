#!/usr/bin/env python3
"""Prepare pinned Debian packages and upstream Git for offline builds.

The catalog is reviewed source, never a resolver input. Installation requires
the recorded Python image's real dpkg status and preserves Debian's own records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
CATALOG = "os-packages.json"
BASE_STATUS = Path("/var/lib/dpkg/status")
GIT_PATH = Path("/usr/local/bin/git")
GIT_NOTICE = Path("/usr/local/share/doc/git/copyright")
GIT_BUILD_RECEIPT = Path("/usr/local/share/offline-ai/git-build.json")
ERROR = "Offline OS package preparation failed"
HASH = re.compile(r"[0-9a-f]{64}\Z")
NAME = re.compile(r"[a-z0-9][a-z0-9+.-]*\Z")
VERSION = re.compile(r"[0-9][A-Za-z0-9.+:~\-]*\Z")
UPSTREAM_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+\Z")
ROOTS = {"libatomic1", "libgomp1", "libstdc++6", "libgcc-s1"}
QUERY = "${Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n"


class PreparationError(RuntimeError):
    """Details are not printed by the CLI."""


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PreparationError("duplicate-key")
        result[key] = value
    return result


def digest(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise PreparationError("regular-file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value)


def check_git_source(source):
    version = source.get("version", "")
    filename = f"git-{version}.tar.xz"
    if (not matches(UPSTREAM_VERSION, version)
            or source.get("filename") != filename
            or source.get("url") != "https://www.kernel.org/pub/software/scm/git/" + filename
            or not matches(HASH, source.get("sha256"))
            or not matches(HASH, source.get("signature_sha256"))
            or not matches(re.compile(r"[0-9A-F]{40}"), source.get("signer_fingerprint"))
            or not matches(re.compile(r"[0-9a-f]{40}"), source.get("tag_commit"))
            or type(source.get("size_bytes")) is not int
            or not 0 < source["size_bytes"] <= 16 * 1024 * 1024):
        raise PreparationError("git-source")


def read_catalog(path):
    digest(path)
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict):
        raise PreparationError("catalog")
    schema = data.get("schema_version")
    if (type(schema) is not int
            or (schema, data.get("distribution")) not in (
                (1, "bookworm"), (2, "trixie"), (3, "trixie"), (4, "trixie"))
            or data.get("architecture") != "amd64"
            or not matches(re.compile(r"docker.io/library/python@sha256:[0-9a-f]{64}"),
                           data.get("base_image"))
            or not matches(HASH, data.get("base_status_sha256"))):
        raise PreparationError("catalog")
    packages, baseline = data.get("packages"), data.get("required_base")
    if (not isinstance(packages, list) or not 1 <= len(packages) <= 64
            or not isinstance(baseline, dict) or not 1 <= len(baseline) <= 128):
        raise PreparationError("catalog")
    for name, version in baseline.items():
        if not matches(NAME, name) or not matches(VERSION, version):
            raise PreparationError("catalog")
    upgrades = data.get("base_upgrades")
    if schema == 4:
        if (not isinstance(upgrades, dict) or len(upgrades) > 64
                or type(data.get("base_installed_package_count")) is not int
                or data["base_installed_package_count"] != len(baseline)
                or any(name not in baseline or not matches(VERSION, old)
                       or old != baseline[name] for name, old in upgrades.items())):
            raise PreparationError("base-upgrades")
    elif "base_upgrades" in data:
        raise PreparationError("base-upgrades")
    names, filenames, total = set(), set(), 0
    for package in packages:
        if not isinstance(package, dict):
            raise PreparationError("catalog")
        name, version = package.get("name", ""), package.get("version", "")
        architecture = package.get("architecture")
        filename, url = package.get("filename", ""), package.get("url", "")
        if not all(isinstance(value, str) for value in (name, version, filename, url)):
            raise PreparationError("catalog")
        if (not NAME.fullmatch(name) or not VERSION.fullmatch(version)
                or architecture not in ("amd64", "all")
                or filename != f"{name}_{version.split(':', 1)[-1]}_{architecture}.deb"
                or not package_url_matches(url, filename)
                or not matches(HASH, package.get("sha256"))
                or type(package.get("size_bytes")) is not int
                or not 0 < package["size_bytes"] <= 16 * 1024 * 1024
                or name in names or filename in filenames or (schema != 4 and name in baseline)):
            raise PreparationError("catalog")
        names.add(name)
        filenames.add(filename)
        total += package["size_bytes"]
    if total > 64 * 1024 * 1024 or not ROOTS <= names | set(baseline):
        raise PreparationError("catalog")
    if schema == 4 and set(upgrades) != names & set(baseline):
        raise PreparationError("base-upgrades")
    if schema in (1, 2) and ("git" not in names | set(baseline) or "git_source" in data):
        raise PreparationError("git-source")
    if schema == 1 and "git_executable" in data:
        raise PreparationError("git-executable")
    if schema == 2:
        extracted = data.get("git_executable")
        if (not isinstance(extracted, dict) or set(extracted) != {"sha256", "copyright_sha256"}
                or not all(isinstance(value, str) and HASH.fullmatch(value)
                           for value in extracted.values())
                or "git" not in names or any(name == "curl" or name.startswith("libcurl")
                                             for name in names | set(baseline))):
            raise PreparationError("git-executable")
    if schema in (3, 4):
        if ("git_executable" in data or not isinstance(data.get("git_source"), dict)
                or any(name == "git" or name == "curl" or name.startswith("libcurl")
                       for name in names | set(baseline))):
            raise PreparationError("git-source")
        check_git_source(data["git_source"])
    return data


def package_url_matches(url, filename):
    """Accept exact package paths on Debian's live or dated snapshot archive."""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.query or parsed.fragment:
        return False
    pool = r"/[a-z0-9]+/[a-z0-9+.-]+/"
    if parsed.netloc == "deb.debian.org":
        prefix = r"/(?:debian/pool/main|debian-security/pool/updates/main)"
        basename = filename
    elif parsed.netloc == "snapshot.debian.org":
        stamp = r"[0-9]{8}T[0-9]{6}Z"
        prefix = (r"/archive/(?:debian/" + stamp + r"/pool/main|debian-security/"
                  + stamp + r"/pool/updates/main)")
        basename = urllib.parse.quote(filename, safe="._-")
    else:
        return False
    return re.fullmatch(prefix + pool + re.escape(basename), parsed.path) is not None


def command(arguments, *, capture=False):
    result = subprocess.run(
        [str(arg) for arg in arguments], stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, check=True, timeout=300,
        env={"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
             "LC_ALL": "C", "DEBIAN_FRONTEND": "noninteractive"})
    value = result.stdout or b""
    if len(value) > 65536:
        raise PreparationError("command-output")
    return value


def check_base_upgrades(catalog):
    """Use Debian's version ordering, including epochs and pre-release suffixes."""
    upgrades = catalog.get("base_upgrades", {})
    for package in catalog["packages"]:
        if package["name"] in upgrades:
            command(["dpkg", "--compare-versions", package["version"],
                     "gt", upgrades[package["name"]]])


def download(package, path):
    if path.exists() or path.is_symlink():
        raise PreparationError("destination")
    if urllib.parse.urlsplit(package["url"]).scheme != "https":
        raise PreparationError("download-transport")
    created = False
    try:
        request = urllib.request.Request(
            package["url"], headers={"User-Agent": "offline-ai-os-preparation"})
        with urllib.request.urlopen(request, timeout=90) as response:
            if urllib.parse.urlsplit(response.geturl()).scheme != "https":
                raise PreparationError("download-transport")
            with path.open("xb") as target:
                created = True
                checksum, size = hashlib.sha256(), 0
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > package["size_bytes"]:
                        raise PreparationError("download-size")
                    checksum.update(chunk)
                    target.write(chunk)
        if size != package["size_bytes"] or checksum.hexdigest() != package["sha256"]:
            raise PreparationError("download-integrity")
        path.chmod(0o644)
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        raise


def download_failure(asset, index, error):
    """Retain validated identity; index is packages order then Git, from zero."""
    failure = {"asset_index": index, "asset_sha256": asset["sha256"],
               "category": "unexpected_error"}
    if isinstance(error, urllib.error.HTTPError):
        failure["category"] = "http_error"
        if type(error.code) is int and 100 <= error.code <= 599:
            failure["http_status"] = error.code
    elif isinstance(error, TimeoutError):
        failure["category"] = "timeout"
    elif isinstance(error, urllib.error.URLError):
        failure["category"] = "transport_error"
    elif isinstance(error, PreparationError):
        reason = error.args[0] if len(error.args) == 1 else None
        if type(reason) is str:
            failure["category"] = {
                "destination": "destination_exists", "download-transport": "transport_refused",
                "download-size": "size_limit", "download-integrity": "integrity_error",
            }.get(reason, "unexpected_error")
    elif isinstance(error, OSError):
        failure["category"] = "local_io_error"
    elif isinstance(error, KeyboardInterrupt):
        failure["category"] = "interrupted"
    return failure


def verify_packages(directory, catalog):
    debs = directory / "debs"
    if debs.is_symlink() or not debs.is_dir():
        raise PreparationError("package-directory")
    expected = {p["filename"] for p in catalog["packages"]}
    if {p.name for p in debs.iterdir()} != expected:
        raise PreparationError("package-set")
    paths = []
    for package in catalog["packages"]:
        path = debs / package["filename"]
        if digest(path) != package["sha256"] or path.stat().st_size != package["size_bytes"]:
            raise PreparationError("package-integrity")
        raw = command(["dpkg-deb", "--field", path, "Package", "Version", "Architecture"],
                      capture=True)
        fields = unique_object(line.split(": ", 1) for line in raw.decode().splitlines())
        if fields != {"Package": package["name"], "Version": package["version"],
                      "Architecture": package["architecture"]}:
            raise PreparationError("package-identity")
        paths.append(path)
    return paths


def verify_installed_versions(expected, *, complete):
    selected = [] if complete else sorted(expected)
    raw = command(["dpkg-query", "--show", "--showformat=" + QUERY, *selected], capture=True)
    actual = {}
    for line in raw.decode().splitlines():
        name, version, architecture, status = line.split("\t")
        if name in actual or status != "ii " or architecture not in ("amd64", "all"):
            raise PreparationError("installed-status")
        actual[name] = version
    if actual != expected or command(["dpkg", "--audit"], capture=True):
        raise PreparationError("installed-versions")
    return actual


def installed_versions(catalog):
    expected = dict(catalog["required_base"])
    expected.update({p["name"]: p["version"] for p in catalog["packages"]
                     if not (p["name"] == "git" and "git_executable" in catalog)})
    return verify_installed_versions(expected, complete=catalog["schema_version"] == 4)


def local_git(package_path, record):
    """Install only the verified local Git executable and its upstream notice."""
    upload_pack = GIT_PATH.with_name("git-upload-pack")
    if any(path.exists() or path.is_symlink() for path in (GIT_PATH, GIT_NOTICE, upload_pack)):
        raise PreparationError("git-destination")
    with tempfile.TemporaryDirectory(prefix="offline-local-git-") as directory:
        root = Path(directory).resolve(strict=True)
        command(["dpkg-deb", "--extract", package_path, root])
        binary = root / "usr/bin/git"
        copyright_notice = root / "usr/share/doc/git/copyright"
        for path, key in ((binary, "sha256"), (copyright_notice, "copyright_sha256")):
            if not path.resolve(strict=True).is_relative_to(root) or digest(path) != record[key]:
                raise PreparationError("git-executable-integrity")
        for source, target, mode in ((binary, GIT_PATH, 0o755),
                                     (copyright_notice, GIT_NOTICE, 0o644)):
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open("rb") as incoming, target.open("xb") as output:
                shutil.copyfileobj(incoming, output)
                os.fchmod(output.fileno(), mode)
        # Local file:// clones use this builtin, without Git's HTTP helpers.
        upload_pack.symlink_to(GIT_PATH.name)


def git_identity(source, binary, notice):
    return {"origin": "upstream", "architecture": "amd64", "version": source["version"],
            "source_sha256": source["sha256"], "tag_commit": source["tag_commit"],
            "sha256": digest(binary), "copyright_sha256": digest(notice)}


def compile_git(directory, source, destination):
    archive = directory / source["filename"]
    if digest(archive) != source["sha256"] or archive.stat().st_size != source["size_bytes"]:
        raise PreparationError("git-source-integrity")
    with tempfile.TemporaryDirectory(prefix="offline-git-build-") as temporary:
        with tarfile.open(archive, "r:xz") as bundle:
            bundle.extractall(temporary, filter="data")
        checkout = Path(temporary) / f"git-{source['version']}"
        subprocess.run(
            ["make", "-s", "-j4", "prefix=/usr/local", "sysconfdir=/etc",
             "NO_CURL=YesPlease", "NO_OPENSSL=YesPlease",
             "NO_RUST=YesPlease", "USE_LIBPCRE=YesPlease",
             "CFLAGS=-O2 -g0 -fstack-protector-strong -D_FORTIFY_SOURCE=2",
             "LDFLAGS=-Wl,-z,relro,-z,now", "git"],
            cwd=checkout, stdin=subprocess.DEVNULL, check=True, timeout=900,
        )
        for name, mode in (("git", 0o755), ("COPYING", 0o644)):
            digest(checkout / name)
            with (checkout / name).open("rb") as incoming, (destination / name).open("xb") as output:
                shutil.copyfileobj(incoming, output)
                os.fchmod(output.fileno(), mode)
    return git_identity(source, destination / "git", destination / "COPYING")


def installed_git(source):
    receipt = json.loads(GIT_BUILD_RECEIPT.read_bytes(), object_pairs_hook=unique_object)
    expected = git_identity(source, GIT_PATH, GIT_NOTICE)
    version = f"git version {source['version']}\n".encode("ascii")
    if (receipt.get("status") != "compiled" or receipt.get("local_git") != expected
            or command([GIT_PATH, "--version"], capture=True) != version):
        raise PreparationError("git-build-identity")
    GIT_PATH.with_name("git-upload-pack").symlink_to(GIT_PATH.name)
    return expected


def write_receipt(path, record):
    with path.open("x", encoding="utf-8") as stream:
        os.fchmod(stream.fileno(), 0o600)
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--destination", type=Path)
    mode.add_argument("--install", type=Path)
    mode.add_argument("--compile-git", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    record = {"schema_version": 1, "kind": "offline-os-packages",
              "status": "failed", "last_stage": "preflight",
              "release_qualified": False, "runner_registration_qualified": False}
    can_record = False
    try:
        if args.receipt.exists() or args.receipt.is_symlink():
            raise PreparationError("receipt-exists")
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        can_record = True
        directory = args.install or args.compile_git or HERE
        if directory.is_symlink() or not directory.is_dir():
            raise PreparationError("directory")
        record["last_stage"] = "catalog"
        catalog = read_catalog(directory / CATALOG)
        record.update({"base_image": catalog["base_image"],
                       "base_status_sha256": catalog["base_status_sha256"],
                       "catalog_sha256": digest(directory / CATALOG),
                       "preparer_sha256": digest(HERE / "prepare_os_packages.py"),
                       "base_upgrades": catalog.get("base_upgrades", {}),
                       "package_count": len(catalog["packages"])})
        if catalog["schema_version"] == 4:
            record["last_stage"] = "base-upgrades"
            check_base_upgrades(catalog)
        local_git_package = None
        if "git_executable" in catalog:
            local_git_package = next(p for p in catalog["packages"] if p["name"] == "git")
            record["local_git"] = {"version": local_git_package["version"],
                                   "architecture": local_git_package["architecture"],
                                   "package_sha256": local_git_package["sha256"],
                                   **catalog["git_executable"]}
        git_source = catalog.get("git_source")
        if git_source:
            record["git_source"] = git_source
        if args.compile_git is not None:
            record["last_stage"] = "git-compilation"
            if git_source is None:
                raise PreparationError("git-source")
            record["local_git"] = compile_git(directory, git_source, args.receipt.parent)
            record["status"] = "compiled"
        elif args.destination is not None:
            record["last_stage"] = "preparation"
            images = json.loads((HERE / "base-images.json").read_text(encoding="utf-8"),
                                object_pairs_hook=unique_object)
            if images["python"]["reference"] != catalog["base_image"]:
                raise PreparationError("base-image")
            destination = args.destination
            destination.mkdir(mode=0o755)
            (destination / "debs").mkdir(mode=0o755)
            for name in (CATALOG, "prepare_os_packages.py"):
                (destination / name).write_bytes((HERE / name).read_bytes())
                (destination / name).chmod(0o644)
            record["last_stage"] = "downloads"
            downloads = [(package, destination / "debs" / package["filename"])
                         for package in catalog["packages"]]
            if git_source:
                downloads.append((git_source, destination / git_source["filename"]))
            for index, (asset, path) in enumerate(downloads):
                try:
                    download(asset, path)
                except (Exception, KeyboardInterrupt) as error:
                    record["download_failure"] = download_failure(asset, index, error)
                    raise
            record["last_stage"] = "package-verification"
            verify_packages(destination, catalog)
            record["status"] = "prepared"
        else:
            record["last_stage"] = "base-status"
            if (digest(BASE_STATUS) != catalog["base_status_sha256"]
                    or command(["dpkg", "--print-architecture"], capture=True) != b"amd64\n"):
                raise PreparationError("base-status")
            if catalog["schema_version"] == 4:
                record["last_stage"] = "base-versions"
                verify_installed_versions(catalog["required_base"], complete=True)
            record["last_stage"] = "package-verification"
            paths = verify_packages(directory, catalog)
            record["last_stage"] = "offline-install"
            if local_git_package is not None:
                git_path = directory / "debs" / local_git_package["filename"]
                paths.remove(git_path)
                local_git(git_path, catalog["git_executable"])
            command(["dpkg", "--install", *paths])
            record["last_stage"] = "installed-versions"
            record["installed_versions"] = installed_versions(catalog)
            if git_source:
                record["last_stage"] = "installed-git"
                record["local_git"] = installed_git(git_source)
            record["status"] = "installed"
        record["last_stage"] = "complete"
    except (Exception, KeyboardInterrupt):
        print(ERROR, file=sys.stderr)
    if can_record:
        try:
            write_receipt(args.receipt, record)
        except (Exception, KeyboardInterrupt):
            print(ERROR, file=sys.stderr)
            return 2
    return 0 if record["status"] in ("prepared", "installed", "compiled") else 2


if __name__ == "__main__":
    raise SystemExit(main())
