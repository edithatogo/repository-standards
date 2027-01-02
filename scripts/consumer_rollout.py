#!/usr/bin/env python3
"""Partition 3 CONSUMER ROLLOUT: managed-files sync to registry consumers.

Renders the ``managed_caller`` templates from ``managed-files/manifest.json``
with every ``edithatogo/repository-standards/...@<sha>`` pin rewritten to the
current standards commit, then opens one pinned caller-update PR per consumer
repository listed in ``registry/repositories.json``. Opened PRs enable
squash auto-merge so they ride the consumer merge train / merge queue; this
script never merges a consumer PR directly.

Auth model:
  * Preferred: a GitHub App installation token minted from
    ``CONSUMER_ROLLOUT_APP_ID`` + ``CONSUMER_ROLLOUT_APP_PRIVATE_KEY``.
  * Fallback: ``GITHUB_TOKEN`` is report-only / dry-run. It lists every
    consumer and the PR that would be opened and writes nothing.

Before opening a PR in a consumer, the sync checks for an open issue or PR
carrying an ownership-lock label (see ``LOCK_LABELS``) and skips that repo.
Existing destination files that are not managed callers are never overwritten
(the manifest ``never_force_overwrite`` policy).
"""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

OWNER = "edithatogo"
SOURCE_REPO = "repository-standards"
API = "https://api.github.com"
LOCK_LABELS = ("standards:ownership-lock", "ownership-lock", "managed-files:locked")
PIN_RE = re.compile(r"(edithatogo/repository-standards/[^@\s\"']+@)[0-9a-f]{40}")
ROOT = Path(__file__).resolve().parent.parent


def render(template: str, pin_sha: str) -> str:
    """Rewrite standards pins (and placeholders) in a caller template."""
    rendered = PIN_RE.sub(r"\g<1>" + pin_sha, template)
    return rendered.replace("{{PIN_SHA}}", pin_sha).replace("__PIN_SHA__", pin_sha)


def consumers(registry: dict, only: str = "") -> list[dict]:
    """Every registry consumer except the standards repo itself."""
    rows = []
    for entry in registry.get("repositories", []):
        name = entry.get("name") or str(entry.get("repository", "")).split("/")[-1]
        if not name or name == SOURCE_REPO or entry.get("archived"):
            continue
        if str(entry.get("managed_files", "")).lower() in {"none", "off", "disabled"}:
            continue
        if only and name != only:
            continue
        rows.append({**entry, "name": name})
    return rows


def caller_files(manifest: dict, profile: str) -> list[dict]:
    """Manifest entries delivered as pinned managed callers for a profile."""
    rows = []
    for entry in manifest.get("files", []):
        if entry.get("strategy") != "managed_caller":
            continue
        profiles = entry.get("profiles") or ["*"]
        if "*" not in profiles and profile not in profiles:
            continue
        if entry.get("template") and entry.get("destination"):
            rows.append({**entry, "name": name})
    return rows


class GitHub:
    def __init__(self, token: str) -> None:
        self.token = token

    def call(self, method: str, path: str, payload: dict | None = None):
        if not path.startswith("/"):
            raise ValueError(f"API path must start with '/': {path!r}")
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "repository-standards-consumer-rollout",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPSConnection("api.github.com", timeout=60)
        try:
            conn.request(method, path, body=data, headers=headers)
            response = conn.getresponse()
            body = response.read().decode(errors="replace")
            status = response.status
        finally:
            conn.close()
        if status >= 400:
            try:
                parsed = json.loads(body) if body else {}
            except json.JSONDecodeError:
                parsed = {"message": body[:300]}
            return status, parsed
        return status, json.loads(body) if body else {}

    def must(self, method: str, path: str, payload: dict | None = None) -> dict:
        status, body = self.call(method, path, payload)
        if status >= 300:
            raise RuntimeError(f"{method} {path} -> {status}: {body.get('message', body)}")
        return body


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def app_installation_token(app_id: str, private_key: str) -> str:
    """Mint a GitHub App installation token for the owner's installation."""
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claims = _b64url(json.dumps({"iat": now - 60, "exp": now + 540, "iss": app_id}).encode())
    signing_input = f"{header}.{claims}"
    with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as handle:
        handle.write(private_key if private_key.endswith("\n") else private_key + "\n")
        key_path = handle.name
    try:
        signature = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", key_path],
            input=signing_input.encode(), capture_output=True, check=True,
        ).stdout
    finally:
        os.unlink(key_path)
    jwt = f"{signing_input}.{_b64url(signature)}"
    client = GitHub(jwt)
    installations = client.must("GET", "/app/installations?per_page=100")
    match = next(
        (i for i in installations if (i.get("account") or {}).get("login") == OWNER),
        installations[0] if installations else None,
    )
    if not match:
        raise RuntimeError("GitHub App has no installation")
    token = client.must(
        "POST", f"/app/installations/{match['id']}/access_tokens",
        {"permissions": {"contents": "write", "pull_requests": "write",
                          "issues": "read", "metadata": "read"}},
    )
    return token["token"]


def ownership_locked(client: GitHub, repo: str) -> str | None:
    """Return the lock label if an open issue/PR in the consumer carries one."""
    for label in LOCK_LABELS:
        query = urllib.parse.urlencode({"state": "open", "labels": label, "per_page": 1})
        status, body = client.call("GET", f"/repos/{OWNER}/{repo}/issues?{query}")
        if status == 200 and body:
            return label
    return None


def existing_content(client: GitHub, repo: str, path: str, ref: str) -> str | None:
    query = urllib.parse.urlencode({"ref": ref})
    status, body = client.call("GET", f"/repos/{OWNER}/{repo}/contents/{path}?{query}")
    if status == 404:
        return None
    if status != 200:
        raise RuntimeError(f"GET contents {path} -> {status}: {body.get('message', body)}")
    return base64.b64decode(body.get("content", "")).decode()


def sync_consumer(client: GitHub, entry: dict, files: list[dict], pin_sha: str) -> dict:
    repo = entry["name"]
    meta = client.must("GET", f"/repos/{OWNER}/{repo}")
    if meta.get("archived"):
        return {"repo": repo, "status": "skipped-archived"}
    base = meta.get("default_branch") or "main"
    locked = ownership_locked(client, repo)
    if locked:
        return {"repo": repo, "status": f"skipped-ownership-lock:{locked}"}
    branch = f"standards/consumer-rollout-{pin_sha[:12]}"
    head = urllib.parse.quote(f"{OWNER}:{branch}", safe=":")
    _, open_prs = client.call("GET", f"/repos/{OWNER}/{repo}/pulls?state=open&head={head}")
    if open_prs:
        return {"repo": repo, "status": "pr-already-open", "url": open_prs[0]["html_url"]}
    changes, locally_owned = [], []
    for spec in files:
        desired = render((ROOT / spec["template"]).read_text(), pin_sha)
        current = existing_content(client, repo, spec["destination"], base)
        if current == desired:
            continue
        if current is not None and f"{OWNER}/{SOURCE_REPO}/" not in current:
            locally_owned.append(spec["destination"])
            continue
        changes.append((spec["destination"], desired))
    if not changes:
        return {"repo": repo, "status": "up-to-date", "locally_owned": locally_owned}
    base_sha = client.must("GET", f"/repos/{OWNER}/{repo}/git/ref/heads/{base}")["object"]["sha"]
    base_tree = client.must("GET", f"/repos/{OWNER}/{repo}/git/commits/{base_sha}")["tree"]["sha"]
    tree = [{"path": path, "mode": "100644", "type": "blob", "content": content}
            for path, content in changes]
    new_tree = client.must("POST", f"/repos/{OWNER}/{repo}/git/trees",
                           {"base_tree": base_tree, "tree": tree})["sha"]
    commit = client.must("POST", f"/repos/{OWNER}/{repo}/git/commits", {
        "message": f"chore(standards): update pinned managed callers to {pin_sha[:12]}",
        "tree": new_tree, "parents": [base_sha]})["sha"]
    status, body = client.call("POST", f"/repos/{OWNER}/{repo}/git/refs",
                               {"ref": f"refs/heads/{branch}", "sha": commit})
    if status == 422:  # branch left by an earlier run; fast-forward it
        client.must("PATCH", f"/repos/{OWNER}/{repo}/git/refs/heads/{branch}",
                    {"sha": commit, "force": True})
    elif status >= 300:
        raise RuntimeError(f"create branch -> {status}: {body.get('message', body)}")
    template_path = ROOT / "managed-files/templates/consumer-rollout-pr-body.md"
    body_text = template_path.read_text() if template_path.exists() else ""
    body_text = (body_text.replace("{{PIN_SHA}}", pin_sha)
                 .replace("{{REPO}}", repo)
                 .replace("{{FILES}}", "\n".join(f"- `{p}`" for p, _ in changes)))
    pr = client.must("POST", f"/repos/{OWNER}/{repo}/pulls", {
        "title": f"chore(standards): update pinned managed callers to {pin_sha[:12]}",
        "head": branch, "base": base, "body": body_text})
    auto = "auto-merge-enabled"
    status, _ = client.call("POST", "/graphql", {
        "query": "mutation($id:ID!){enablePullRequestAutoMerge(input:"
                 "{pullRequestId:$id,mergeMethod:SQUASH}){pullRequest{number}}}",
        "variables": {"id": pr["node_id"]}})
    if status >= 300:
        auto = "auto-merge-unavailable"
    return {"repo": repo, "status": f"pr-opened:{auto}", "url": pr["html_url"],
            "files": [p for p, _ in changes], "locally_owned": locally_owned}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("auto", "report-only", "apply"), default="auto")
    parser.add_argument("--pin-sha", default=os.environ.get("PIN_SHA", ""))
    parser.add_argument("--only", default="")
    parser.add_argument("--registry", default=str(ROOT / "registry/repositories.json"))
    parser.add_argument("--manifest", default=str(ROOT / "managed-files/manifest.json"))
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", args.pin_sha or ""):
        print("::error::--pin-sha must be a full 40-character commit SHA")
        return 2
    registry = json.loads(Path(args.registry).read_text())
    manifest = json.loads(Path(args.manifest).read_text())
    targets = consumers(registry, args.only.strip())
    app_id = os.environ.get("CONSUMER_ROLLOUT_APP_ID", "").strip()
    app_key = os.environ.get("CONSUMER_ROLLOUT_APP_PRIVATE_KEY", "").strip()
    mode, client, auth = "report-only", None, "GITHUB_TOKEN fallback (report-only)"
    if args.mode != "report-only" and app_id and app_key:
        try:
            client = GitHub(app_installation_token(app_id, app_key))
            mode, auth = "apply", "GitHub App installation token"
        except Exception as error:  # fall back rather than write with GITHUB_TOKEN
            print(f"::warning::app token unavailable ({error}); report-only fallback")
    elif args.mode == "apply":
        print("::warning::apply requested but app credentials absent; report-only fallback")
    print(f"Consumer rollout: mode={mode} auth={auth} pin={args.pin_sha} consumers={len(targets)}")
    results, errors = [], 0
    for entry in targets:
        files = caller_files(manifest, entry.get("profile", ""))
        if mode == "report-only":
            results.append({"repo": entry["name"], "status": "would-open-pr",
                            "files": [f["destination"] for f in files]})
            continue
        try:
            results.append(sync_consumer(client, entry, files, args.pin_sha))
        except Exception as error:
            errors += 1
            results.append({"repo": entry["name"], "status": f"error:{error}"})
    lines = ["## Consumer rollout (managed-files sync)", "",
             f"- Mode: **{mode}** ({auth})", f"- Pin: `{args.pin_sha}`",
             f"- Registry consumers: **{len(targets)}**", "",
             "| Consumer | Result |", "| --- | --- |"]
    for row in results:
        detail = row["status"] + (f" {row['url']}" if row.get("url") else "")
        lines.append(f"| {row['repo']} | {detail} |")
        print(json.dumps(row, sort_keys=True))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
