from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evidence_queue as eq  # noqa: E402


def test_ranking_drops_passing_and_orders_severity() -> None:
    queue = eq.normalize({"items": [
        {"repository": "o/low", "check": "a", "severity": "low", "status": "failing"},
        {"repository": "o/crit", "check": "b", "severity": "critical",
         "status": "failing", "private": True},
        {"repository": "o/ok", "check": "c", "status": "passed"},
    ]})
    assert [item["repository"] for item in queue] == ["o/crit", "o/low"]
    assert queue[0]["rank"] == 1
    assert queue[0]["runner"]["route"] == "pleiadesnas"


def test_one_owner_lock() -> None:
    allowed, labels = eq.claim([], "agent-a")
    assert allowed and labels == ["agent-lock:agent-a"]
    allowed, labels2 = eq.claim(labels, "agent-b")
    assert not allowed and labels2 == labels
    assert eq.claim(labels, "agent-a")[0]
    assert eq.release(labels, "agent-a") == []
    assert eq.concurrency_group("o/Repo", "PR 7") == "evidence-queue-o-repo-pr-7"


def test_runner_routing_conserves_private_minutes() -> None:
    assert eq.runner_for(private=True)["runs_on"] == eq.PLEIADES_LABELS
    fallback = eq.runner_for(private=True, self_hosted_available=False)
    assert fallback == {"runs_on": "ubuntu-latest", "route": "hosted-fallback",
                        "reason": "pleiadesnas unavailable; hosted fallback"}
    assert eq.runner_for(private=False)["route"] == "hosted-public"


def test_lifecycle_and_requeue() -> None:
    item = eq.normalize([{"repository": "o/r", "check": "x", "status": "failing",
                          "labels": ["agent-lock:agent-a"]}])[0]
    item = eq.transition(item, "attempt")
    item = eq.transition(item, "pr_opened")
    item = eq.transition(item, "merged")
    failed = eq.transition(item, "verify_fail", detail="main red")
    assert failed["state"] == "queued" and failed["attempts"] == 1
    assert failed["owner"] is None and failed["last_failure"] == "main red"
    verified = eq.transition(item, "verify_pass")
    receipt = eq.render_receipt(verified, main_sha="abc123",
                                verified_at="2027-01-03T00:00:00Z")
    assert eq.RECEIPT_MARKER in receipt and "abc123" in receipt


def test_dashboard_is_source_of_truth_and_cli(tmp_path: Path) -> None:
    src = tmp_path / "in.json"
    src.write_text(json.dumps([{"repository": "o/r", "check": "x",
                                "status": "failing", "severity": "high"}]))
    out_json, out_md = tmp_path / "q.json", tmp_path / "q.md"
    assert eq.main(["--input", str(src), "--output-json", str(out_json),
                    "--output-md", str(out_md)]) == 0
    assert json.loads(out_json.read_text())[0]["rank"] == 1
    body = out_md.read_text()
    assert eq.DASHBOARD_MARKER in body and "Source of truth" in body
