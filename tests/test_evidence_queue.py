from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evidence_queue as eq  # noqa: E402


class EvidenceQueueTest(unittest.TestCase):
    def test_ranking_drops_passing_and_orders_severity(self) -> None:
        queue = eq.normalize({"items": [
            {"repository": "o/low", "check": "a", "severity": "low",
             "status": "failing"},
            {"repository": "o/crit", "check": "b", "severity": "critical",
             "status": "failing", "private": True},
            {"repository": "o/ok", "check": "c", "status": "passed"},
        ]})
        self.assertEqual([i["repository"] for i in queue], ["o/crit", "o/low"])
        self.assertEqual(queue[0]["rank"], 1)
        self.assertEqual(queue[0]["runner"]["route"], "pleiadesnas")

    def test_one_owner_lock(self) -> None:
        allowed, labels = eq.claim([], "agent-a")
        self.assertTrue(allowed)
        self.assertEqual(labels, ["agent-lock:agent-a"])
        allowed, labels2 = eq.claim(labels, "agent-b")
        self.assertFalse(allowed)
        self.assertEqual(labels2, labels)
        self.assertTrue(eq.claim(labels, "agent-a")[0])
        self.assertEqual(eq.release(labels, "agent-a"), [])
        self.assertEqual(eq.concurrency_group("o/Repo", "PR 7"),
                         "evidence-queue-o-repo-pr-7")

    def test_runner_routing_conserves_private_minutes(self) -> None:
        self.assertEqual(eq.runner_for(private=True)["runs_on"],
                         eq.PLEIADES_LABELS)
        fallback = eq.runner_for(private=True, self_hosted_available=False)
        self.assertEqual(fallback["route"], "hosted-fallback")
        self.assertEqual(eq.runner_for(private=False)["route"], "hosted-public")

    def test_lifecycle_and_requeue(self) -> None:
        item = eq.normalize([{"repository": "o/r", "check": "x",
                              "status": "failing",
                              "labels": ["agent-lock:agent-a"]}])[0]
        item = eq.transition(item, "attempt")
        item = eq.transition(item, "pr_opened")
        item = eq.transition(item, "merged")
        failed = eq.transition(item, "verify_fail", detail="main red")
        self.assertEqual(failed["state"], "queued")
        self.assertEqual(failed["attempts"], 1)
        self.assertIsNone(failed["owner"])
        verified = eq.transition(item, "verify_pass")
        receipt = eq.render_receipt(verified, main_sha="abc123",
                                    verified_at="2027-01-03T00:00:00Z")
        self.assertIn(eq.RECEIPT_MARKER, receipt)
        self.assertIn("abc123", receipt)

    def test_dashboard_is_source_of_truth_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "in.json"
            src.write_text(json.dumps([{"repository": "o/r", "check": "x",
                                        "status": "failing",
                                        "severity": "high"}]))
            out_json, out_md = root / "q.json", root / "q.md"
            self.assertEqual(eq.main(["--input", str(src),
                                      "--output-json", str(out_json),
                                      "--output-md", str(out_md)]), 0)
            self.assertEqual(json.loads(out_json.read_text())[0]["rank"], 1)
            body = out_md.read_text()
            self.assertIn(eq.DASHBOARD_MARKER, body)
            self.assertIn("Source of truth", body)


if __name__ == "__main__":
    unittest.main()
