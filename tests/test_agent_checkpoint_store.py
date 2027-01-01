"""Unit tests for scripts/agent_checkpoint_store.py."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from agent_checkpoint_store import AgentCheckpointStore


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "agent_checkpoint_store.py"


class AgentCheckpointStoreTests(unittest.TestCase):
    def test_monotonic_save_load_history_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "state.db"
            store = AgentCheckpointStore(db_path)
            self.assertIsNone(store.load_latest("thread-1"))

            first = store.save("thread-1", {"step": "plan", "ok": True})
            second = store.save("thread-1", {"step": "verify", "ok": True}, status="completed")
            self.assertEqual(first["step"], 1)
            self.assertEqual(second["step"], 2)
            self.assertEqual(len(first["state_sha256"]), 64)
            self.assertNotEqual(first["state_sha256"], second["state_sha256"])

            reopened = AgentCheckpointStore(db_path)
            latest = reopened.load_latest("thread-1")
            self.assertIsNotNone(latest)
            self.assertEqual(latest["step"], 2)
            self.assertEqual(latest["status"], "completed")
            self.assertEqual(latest["state"], {"step": "verify", "ok": True})

            history = reopened.list_history("thread-1")
            self.assertEqual([item["step"] for item in history], [2, 1])

    def test_interrupt_and_resume_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AgentCheckpointStore(Path(tmp) / "state.db")
            store.save("pr-42", {"phase": "review"})

            with self.assertRaises(ValueError):
                store.resume("pr-42", {"approved": True})

            interrupted = store.interrupt("pr-42", "awaiting_owner_review", {"pr": 42})
            self.assertEqual(interrupted["status"], "interrupted")
            self.assertEqual(interrupted["interrupt_reason"], "awaiting_owner_review")
            self.assertEqual(interrupted["interrupt_payload"], {"pr": 42})

            resumed = store.resume("pr-42", {"approved": True})
            self.assertEqual(resumed["status"], "resumed")
            self.assertEqual(resumed["step"], 3)
            self.assertEqual(resumed["state"], {"phase": "review", "approved": True})

            with self.assertRaises(ValueError):
                store.resume("pr-42", {"again": True})

    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "cli.db"
            res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--db",
                    str(db_path),
                    "save",
                    "--thread-id",
                    "cli-1",
                    "--state",
                    '{"k":"v"}',
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            saved = json.loads(res.stdout)
            self.assertEqual(saved["step"], 1)

            load_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--db",
                    str(db_path),
                    "load",
                    "--thread-id",
                    "cli-1",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            loaded = json.loads(load_res.stdout)
            self.assertEqual(loaded["state"], {"k": "v"})


if __name__ == "__main__":
    unittest.main()
