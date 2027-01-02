"""Partition 4: evidence queue, ownership locks, and runner routing.

Pipeline: estate collector -> ranked issue queue -> agent attempt -> PR ->
merge -> verify-on-main receipt. Failures are re-queued. The dashboard issue
rendered here is the source of truth for queue state; no gate is weakened
by this module (it only ranks, locks, routes, and records receipts).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

DASHBOARD_MARKER = "<!-- evidence-queue-dashboard:v1 -->"
RECEIPT_MARKER = "<!-- evidence-queue-receipt:v1 -->"
DASHBOARD_TITLE = "[dashboard] Evidence queue (source of truth)"
LOCK_PREFIX = "agent-lock:"
QUEUE_LABEL = "evidence-queue"
PLEIADES_LABELS = ["self-hosted", "pleiadesnas", "linux", "x64"]
HOSTED_FALLBACK = "ubuntu-latest"
SEVERITY = {"critical": 50, "high": 40, "medium": 30, "low": 20, "info": 10}
PASSING = {"pass", "passed", "ok", "success", "verified", "conforming"}
_AGENT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


def lock_label(agent: str) -> str:
    slug = agent.strip().lower()
    if not _AGENT_RE.match(slug):
        msg = f"invalid agent slug: {agent!r}"
        raise ValueError(msg)
    return f"{LOCK_PREFIX}{slug}"


def owners(labels: list[str]) -> list[str]:
    return sorted(
        label[len(LOCK_PREFIX) :]
        for label in labels
        if label.startswith(LOCK_PREFIX) and label[len(LOCK_PREFIX) :]
    )


def claim(labels: list[str], agent: str) -> tuple[bool, list[str]]:
    """Exactly one owning agent per repo/PR/issue; second agent refused."""
    current = owners(labels)
    if current == [agent.strip().lower()]:
        return True, list(labels)
    if current:
        return False, list(labels)
    return True, [*labels, lock_label(agent)]


def release(labels: list[str], agent: str) -> list[str]:
    return [label for label in labels if label != lock_label(agent)]


def concurrency_group(repository: str, subject: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", f"{repository}-{subject}".lower())
    return f"evidence-queue-{slug.strip('-')}"


def runner_for(*, private: bool, self_hosted_available: bool = True) -> dict[str, Any]:
    """Private -> pleiadesnas, hosted fallback if unavailable; public hosted."""
    if private and self_hosted_available:
        return {"runs_on": PLEIADES_LABELS, "route": "pleiadesnas"}
    if private:
        return {"runs_on": HOSTED_FALLBACK, "route": "hosted-fallback",
                "reason": "pleiadesnas unavailable; hosted fallback"}
    return {"runs_on": HOSTED_FALLBACK, "route": "hosted-public"}


def _items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("items", "findings", "queue", "repositories"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def normalize(payload: Any) -> list[dict[str, Any]]:
    """Normalize estate-collector evidence; passing evidence is dropped."""
    queue: list[dict[str, Any]] = []
    for raw in _items(payload):
        status = str(raw.get("status", raw.get("conclusion", ""))).lower()
        if status in PASSING:
            continue
        repository = str(raw.get("repository", raw.get("repo", raw.get("name", "unknown"))))
        check = str(raw.get("check", raw.get("title", raw.get("id", "evidence"))))
        severity = str(raw.get("severity", "medium")).lower()
        if severity not in SEVERITY:
            severity = "medium"
        private = bool(raw.get("private", raw.get("visibility") == "private"))
        attempts = int(raw.get("attempts", 0) or 0)
        age_days = max(0, int(raw.get("age_days", 0) or 0))
        labels = [str(label) for label in raw.get("labels", [])]
        queue.append({
            "id": f"{repository}#{check}", "repository": repository,
            "check": check, "severity": severity,
            "status": status or "failing", "private": private,
            "attempts": attempts, "age_days": age_days,
            "owner": (owners(labels) or [None])[0], "labels": labels,
            "state": str(raw.get("state", "queued")),
            "url": raw.get("url", raw.get("html_url")),
            "runner": runner_for(private=private),
            "score": SEVERITY[severity] + min(age_days, 9) - attempts,
        })
    return rank(queue)


def rank(queue: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(queue, key=lambda i: (-int(i.get("score", 0)),
                     str(i.get("repository", "")), str(i.get("check", ""))))
    for index, item in enumerate(ordered, start=1):
        item["rank"] = index
    return ordered


def transition(item: dict[str, Any], event: str, *, detail: str = "") -> dict[str, Any]:
    """Advance one item; failures re-queue with an incremented attempt."""
    updated = dict(item)
    if event == "attempt":
        if not updated.get("owner"):
            msg = "attempt requires an owning agent lock"
            raise ValueError(msg)
        updated["state"] = "in_progress"
    elif event == "pr_opened":
        updated["state"] = "pr_open"
    elif event == "merged":
        updated["state"] = "verify_pending"
    elif event == "verify_pass":
        updated["state"] = "verified"
    elif event in {"attempt_fail", "pr_closed", "verify_fail"}:
        updated["state"] = "queued"
        updated["attempts"] = int(updated.get("attempts", 0)) + 1
        updated["owner"] = None
        updated["last_failure"] = detail or event
    else:
        msg = f"unknown event: {event}"
        raise ValueError(msg)
    return updated


def render_dashboard(queue: list[dict[str, Any]], *, generated_at: str = "") -> str:
    """Render the dashboard issue body: the queue source of truth."""
    lines = [DASHBOARD_MARKER, "# Evidence queue dashboard", "",
             "Source of truth for partition 4. Lifecycle: estate collector -> "
             "ranked queue -> agent attempt (one `agent-lock:<agent>` owner) -> "
             "PR -> merge -> verify-on-main receipt. Failures are re-queued.", ""]
    if generated_at:
        lines += [f"Generated: {generated_at}", ""]
    if not queue:
        lines.append("Queue is empty: no failing evidence.")
    else:
        lines += ["| Rank | Repository | Check | Severity | Owner | Runner | State | Attempts |",
                  "| ---: | --- | --- | --- | --- | --- | --- | ---: |"]
        for item in rank([dict(entry) for entry in queue]):
            runner = item.get("runner", {}).get("route", "")
            lines.append(f"| {item['rank']} | {item['repository']} | {item['check']} "
                         f"| {item['severity']} | {item.get('owner') or '-'} "
                         f"| {runner} | {item.get('state', 'queued')} "
                         f"| {item.get('attempts', 0)} |")
    lines += ["", "Private-repo verification routes to `pleiadesnas` self-hosted "
              "labels, with hosted fallback only when that runner is unavailable "
              "(see `docs/evidence-queue.md`). No required gate is weakened."]
    return "\n".join(lines) + "\n"


def render_receipt(item: dict[str, Any], *, main_sha: str, verified_at: str,
                   evidence_url: str = "") -> str:
    if item.get("state") != "verified":
        msg = "receipt requires a verified item"
        raise ValueError(msg)
    lines = [RECEIPT_MARKER,
             f"Verify-on-main receipt: `{item['repository']}` / `{item['check']}` "
             f"verified on main `{main_sha}` at {verified_at}."]
    if evidence_url:
        lines.append(f"Evidence: {evidence_url}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="collector JSON")
    parser.add_argument("--output-json", default="evidence-queue.json")
    parser.add_argument("--output-md", default="evidence-queue.md")
    parser.add_argument("--generated-at", default="")
    args = parser.parse_args(argv)
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    queue = normalize(payload)
    Path(args.output_json).write_text(json.dumps(queue, indent=2) + "\n", encoding="utf-8")
    Path(args.output_md).write_text(
        render_dashboard(queue, generated_at=args.generated_at), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
