"""Install, publish or verify the private, read-only CKAN metadata portal."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import secrets
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

import catalogue_publication as publication
import catalogue_unity as uc
import dataset_catalogue as dc
from dataset_catalogue import encode, require

BASE = Path(__file__).resolve().parents[1]
STACK = BASE / "tooling" / "ckan" / "compose.yaml"
URL = "http://127.0.0.1:5080"
UC = "http://127.0.0.1:18081/api/2.1/unity-catalog/"


def private(path):
    require(
        path.is_absolute()
        and not path.is_symlink()
        and path.resolve() == path
        and re.fullmatch(r"[a-zA-Z0-9/_.-]+", str(path))
        and not path.is_relative_to(BASE),
        "absolute private directory required",
    )
    require(
        path.stat().st_uid == os.getuid() and path.stat().st_mode & 0o077 == 0,
        "owner-only directory required",
    )
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        check=False,
    )
    require(
        result.returncode != 0
        and not any(
            (p / ".git").is_file() or (p / ".git" / "HEAD").exists() for p in (path, *path.parents)
        ),
        "state inside a repository",
    )


def setup(state):
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    private(state)
    public = state / "public"
    require(not public.is_symlink(), "invalid lease directory")
    public.mkdir(exist_ok=True)
    public.chmod(0o755)
    env = state / "portal.env"
    if not env.exists():
        with os.fdopen(os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            print("PG_ADMIN=" + secrets.token_hex(32), file=f)
            print("PG_APP=" + secrets.token_hex(32), file=f)
            print("CKAN_STATE=" + str(state), file=f)


def compose(state, *args, cards=None):
    envfile = state / "portal.env"
    require(
        not envfile.is_symlink() and not envfile.stat().st_mode & 0o077, "private setup required"
    )
    cmd = ["docker", "compose", "--env-file", str(envfile), "-f", str(STACK)]
    # A VFS host can use a verified single-layer local Solr image.
    local = state / "host.yaml"
    if local.exists():
        proof = json.loads((state / "host-proof.json").read_bytes())
        require(
            re.fullmatch("ckan/ckan-solr@sha256:[a-f0-9]{64}", proof["upstream"])
            and proof["upstream"] in STACK.read_text()
            and proof["matched"] > 0
            and proof["config"] is True,
            "local image verification missing",
        )
        image = "estate-local/ckan-solr-vfs:" + proof["upstream"].split(":")[-1][:16]
        require(
            local.read_text()
            == f"services:\n  solr:\n    image: {image}\n    pull_policy: never\n",
            "unexpected local override",
        )
        actual = subprocess.check_output(
            ["docker", "image", "inspect", "-f", "{{.Id}}", image], text=True
        ).strip()
        require(actual == proof["local"], "local image changed")
        cmd.extend(["-f", str(local)])
    result = subprocess.run(
        [*cmd, *args],
        input=encode(cards) if cards is not None else b"",
        capture_output=True,
        check=False,
        timeout=480,
    )
    if result.returncode:
        with (state / "last-error.log").open("wb") as log:
            log.write(result.stdout + result.stderr)
        raise RuntimeError("CKAN operation failed. Inspect the private operator log.")
    return result.stdout.decode()


def worker(state, operation, cards=None):
    output = compose(
        state, "exec", "-T", "ckan", "python", "/opt/portal/actions.py", operation, cards=cards
    )
    (line,) = [s for s in output.splitlines() if s.startswith("CKAN_RESULT ")]
    return json.loads(line.removeprefix("CKAN_RESULT "))


def action(name, **query):
    url = f"{URL}/api/3/action/{name}?" + urlencode(query)
    with build_opener(ProxyHandler({}), dc.NoRedirect()).open(url, timeout=30) as stream:
        data = json.load(stream)
    require(data["success"] is True, "anonymous CKAN request failed")
    return data["result"]


def verify(cards):
    desired = dc.unique(cards, "name")
    require(sorted(action("package_list")) == sorted(desired), "CKAN listing mismatch")
    results = action("package_search", rows=1000, q="*:*")
    require(
        results["count"] == len(cards)
        and set(dc.unique(results["results"], "name")) == set(desired),
        "CKAN search coverage mismatch",
    )

    def check(row):
        expected = desired[row["name"]]
        require(
            row["private"] is False
            and row["state"] == "active"
            and not any(
                row.get(key)
                for key in ("author", "author_email", "maintainer", "maintainer_email", "groups")
            )
            and all(
                row.get(k) == expected[k]
                for k in ("title", "version", "url", "notes", "license_id")
            ),
            "unapproved package fields",
        )
        require(
            sorted(x["name"] for x in row["tags"]) == sorted(x["name"] for x in expected["tags"])
            and sorted((x["key"], x["value"]) for x in row["extras"])
            == sorted((x["key"], x["value"]) for x in expected["extras"]),
            "unexpected CKAN metadata",
        )
        by_name = dc.unique(row["resources"], "name")
        require(len(by_name) == len(expected["resources"]), "unexpected resource count")
        for link in expected["resources"]:
            current = by_name[link["name"]]
            require(
                not current.get("datastore_active")
                and not current.get("url_type")
                and not current.get("cache_url")
                and all(current[k] == v for k, v in link.items()),
                "unexpected CKAN resource",
            )

    for row in results["results"]:
        check(row)

    def detail(name):
        row = action("package_show", id=name)
        require(row["name"] == name, "wrong CKAN record")
        check(row)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(detail, desired))
    return {
        "records": len(cards),
        "resources": sum(len(c["resources"]) for c in cards),
        "projection_sha256": sha256(encode(cards)).hexdigest(),
    }


def expiry(observed, issued):
    return int(min(issued + 8 * 3600, observed.timestamp() + 36 * 3600))


def lease(state, owner):
    """A crash or missed owner refresh cannot leave the catalogue open indefinitely."""
    source = json.loads((owner / "receipt.json").read_bytes())
    expires = expiry(datetime.fromisoformat(source["hub_observed"]), time.time())
    require(expires > time.time(), "expired owner snapshot")
    with tempfile.NamedTemporaryFile(mode="w", dir=state / "public", delete=False) as f:
        f.write(str(expires))
    path = Path(f.name)
    path.chmod(0o644)
    path.replace(state / "public" / "until")
    return expires


def project(owner):
    # Never forward an operator credential to the anonymous provider lookups or CKAN.
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "HF_TOKEN"):
        os.environ.pop(name, None)
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = "localhost,127.0.0.1"
    uc.API = UC
    os.environ["UC_TOKEN"] = subprocess.check_output(
        ["docker", "exec", "estate-owner-catalogue", "bin/uc-admin-token"], text=True, timeout=45
    ).strip()
    try:
        return publication.snapshot(owner)
    finally:
        os.environ.pop("UC_TOKEN", None)


def refresh_status(owner, state, since):
    """Check local evidence for one interval. Never publish or revoke a lease here."""
    start = datetime.fromisoformat(since)
    require(start.tzinfo is not None and start <= datetime.now(UTC), "invalid interval start")
    with (state / "sync.lock").open("r") as sync, (owner / "refresh.lock").open("r") as source:
        for lock in (sync, source):
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        publication.plans(owner)
        raw = (owner / "receipt.json").read_bytes()
        receipt = json.loads(raw)
        portal = json.loads((state / "receipt.json").read_bytes())
        require(
            portal.get("owner_receipt_sha256") == sha256(raw).hexdigest(),
            "different owner receipt",
        )
        observed = datetime.fromisoformat(receipt["hub_observed"])
        verified = datetime.fromisoformat(receipt["verified_at"])
        published = portal["verified_at"]
        until = portal["valid_until"]
        now = time.time()
        require(
            type(published) is int
            and type(until) is int
            and 0 <= (verified - observed).total_seconds() <= 1800
            and int(verified.timestamp()) <= published <= now < until <= expiry(observed, published)
            and int((state / "public/until").read_text()) == until,
            "unverified publication window",
        )
        counts = portal["counts"]
        total = portal["records"]
        require(
            isinstance(counts, dict)
            and set(counts) == {"created", "updated", "unchanged", "withdrawn"},
            "invalid CKAN counts",
        )
        require(
            all(
                type(n) is int and n >= 0
                for n in (total, portal["compared"], portal["replay_writes"], *counts.values())
            )
            and portal["replay_writes"] == 0
            and total == portal["compared"] == sum(counts.values()) - counts["withdrawn"]
            and re.fullmatch("[0-9a-f]{64}", portal["projection_sha256"]),
            "incomplete CKAN comparison",
        )
        return {
            "fresh": observed >= start,
            "hub_observed": observed.astimezone(UTC).isoformat(),
            "owner_verified": verified.astimezone(UTC).isoformat(),
            "ckan_verified": datetime.fromtimestamp(published, UTC).isoformat(),
            "valid_until": datetime.fromtimestamp(until, UTC).isoformat(),
            "records": total,
        }


def operate(owner, state, mode, since=None):
    private(owner)
    if mode == "start":
        setup(state)
    private(state)
    require(
        owner != state
        and not state.is_relative_to(owner)
        and not owner.is_relative_to(state)
        and not (state / "public").is_symlink(),
        "keep CKAN and UC state separate",
    )
    if mode == "status":
        return refresh_status(owner, state, since)
    until = state / "public" / "until"
    with (state / "sync.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if mode != "verify":
            until.unlink(missing_ok=True)
        if mode == "suspend":
            return {"open": False}
        if mode == "stop":
            compose(state, "stop")
            return {"stopped": True}
        if mode == "start":
            compose(state, "up", "-d", "--wait", "--wait-timeout", "300")
            return worker(state, "init")
        try:
            with (owner / "refresh.lock").open("r") as source:
                fcntl.flock(source, fcntl.LOCK_SH | fcntl.LOCK_NB)
                cards = project(owner)
                if mode == "sync":
                    result = worker(state, "sync", cards)
                    require(
                        result["replay_writes"] == 0 and result["compared"] == len(cards),
                        "incomplete replay",
                    )
                    result["valid_until"] = lease(state, owner)
                else:
                    result = {}
                result.update(verify(cards))
                if mode == "sync":
                    result["verified_at"] = int(time.time())
                    digest = sha256((owner / "receipt.json").read_bytes()).hexdigest()
                    dc.save(state / "receipt.json", {**result, "owner_receipt_sha256": digest})
                return result
        except BaseException:
            until.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    os.umask(0o077)
    require(not os.getenv("CI") and not os.getenv("GITHUB_ACTIONS"), "operator use only")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner", type=Path)
    parser.add_argument("state", type=Path)
    parser.add_argument("mode", choices=("start", "sync", "verify", "status", "suspend", "stop"))
    parser.add_argument("--since", help="Earliest acceptable feed timestamp, including UTC offset")
    args = parser.parse_args()
    if (args.mode == "status") != (args.since is not None):
        parser.error("use --since with status only")
    if args.mode == "status":
        try:
            result = operate(args.owner, args.state, args.mode, args.since)
        except (OSError, ValueError, LookupError, TypeError, AttributeError, OverflowError):
            print(json.dumps({"fresh": False, "error": "unverified receipts"}))
            raise SystemExit(1) from None
        print(json.dumps(result))
        raise SystemExit(0 if result["fresh"] else 2)
    print(json.dumps(operate(args.owner, args.state, args.mode)))
