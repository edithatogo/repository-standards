"""Unit tests for scripts/agent_checkpoint_store.py."""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from agent_checkpoint_store import AgentCheckpointStore

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "agent_checkpoint_store.py"


def _save_from_process(db_path, writer, expected_step):
    store = AgentCheckpointStore(Path(db_path))
    try:
        return store.save("shared", {"writer": writer}, expected_step=expected_step)["step"]
    except ValueError:
        return "stale"


class AgentCheckpointStoreTests(unittest.TestCase):
    def test_corrupt_state_is_rejected_before_read_or_transition_without_rewriting(self):
        for operation in ("load_latest", "list_history", "save", "interrupt", "resume"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as tmp:
                db_path = Path(tmp) / "state.db"
                store = AgentCheckpointStore(db_path)
                store.save("thread", {"phase": "review"})
                if operation == "resume":
                    store.interrupt("thread", "waiting")
                with sqlite3.connect(db_path) as conn:
                    conn.execute("UPDATE checkpoints SET state_json = ?", ('{"phase":"changed"}',))
                    before = conn.execute("SELECT * FROM checkpoints ORDER BY step").fetchall()
                args = {
                    "save": ("thread", {"phase": "complete"}),
                    "interrupt": ("thread", "waiting"),
                }.get(operation, ("thread",))
                with self.assertRaisesRegex(ValueError, "checkpoint state digest mismatch"):
                    getattr(store, operation)(*args)
                with sqlite3.connect(db_path) as conn:
                    self.assertEqual(conn.execute("SELECT * FROM checkpoints ORDER BY step").fetchall(), before)

    def test_matching_digest_does_not_admit_noncanonical_or_nonobject_state(self):
        for state_json in ('[]', '{ "phase": "review" }', '{"k":1,"k":2}', '{"k":NaN}'):
            with self.subTest(state_json=state_json), tempfile.TemporaryDirectory() as tmp:
                db_path = Path(tmp) / "state.db"
                store = AgentCheckpointStore(db_path)
                store.save("thread", {})
                with sqlite3.connect(db_path) as conn:
                    conn.execute(
                        "UPDATE checkpoints SET state_json = ?, state_sha256 = ?",
                        (state_json, hashlib.sha256(state_json.encode()).hexdigest()),
                    )
                with self.assertRaises(ValueError):
                    store.load_latest("thread")

    def test_transitions_cannot_skip_resume_or_reopen_completed_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AgentCheckpointStore(Path(tmp) / "state.db")
            with self.assertRaises(ValueError):
                store.interrupt("missing", "waiting")
            self.assertIsNone(store.load_latest("missing"))
            for status in ("unknown", "interrupted", "resumed"):
                with self.assertRaises(ValueError):
                    store.save("thread", {}, status=status)
            store.save("thread", {})
            store.interrupt("thread", "waiting")
            for operation, args in (("interrupt", ("thread", "again")), ("save", ("thread", {}))):
                with self.assertRaises(ValueError):
                    getattr(store, operation)(*args)
            store.resume("thread")
            store.save("thread", {}, status="completed")
            for operation, args in (("save", ("thread", {})), ("interrupt", ("thread", "again")),
                                    ("resume", ("thread",))):
                with self.assertRaises(ValueError):
                    getattr(store, operation)(*args)
            self.assertEqual([row["step"] for row in store.list_history("thread")], [4, 3, 2, 1])

    def test_expected_step_rejects_stale_save_interrupt_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AgentCheckpointStore(Path(tmp) / "state.db")
            store.save("thread", {}, expected_step=0)
            for operation, args in (("save", ("thread", {})), ("interrupt", ("thread", "waiting"))):
                with self.assertRaisesRegex(ValueError, "checkpoint step changed"):
                    getattr(store, operation)(*args, expected_step=0)
            store.interrupt("thread", "waiting", expected_step=1)
            with self.assertRaisesRegex(ValueError, "checkpoint step changed"):
                store.resume("thread", expected_step=1)
            store.resume("thread", expected_step=2)
            with self.assertRaises(ValueError):
                store.save("thread", {}, expected_step=True)
            self.assertEqual(store.load_latest("thread")["step"], 3)

    def test_native_process_writers_serialize_and_only_one_stale_update_is_admitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "state.db"
            AgentCheckpointStore(db_path)
            with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
                futures = [pool.submit(_save_from_process, str(db_path), writer, None) for writer in range(8)]
                self.assertEqual(sorted(f.result(timeout=30) for f in futures), list(range(1, 9)))
                contenders = [pool.submit(_save_from_process, str(db_path), writer, 8) for writer in range(2)]
                outcomes = [f.result(timeout=30) for f in contenders]
            self.assertCountEqual(outcomes, [9, "stale"])
            history = AgentCheckpointStore(db_path).list_history("shared")
            self.assertEqual([row["step"] for row in history], list(range(9, 0, -1)))

    def test_process_exit_before_commit_rolls_back_and_restart_preserves_next_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "state.db"
            store = AgentCheckpointStore(db_path)
            committed = store.save("thread", {"phase": "committed"})
            program = """
import os
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from agent_checkpoint_store import AgentCheckpointStore
store = AgentCheckpointStore(Path(sys.argv[2]))
append = store._append
def exit_before_commit(*args, **kwargs):
    append(*args, **kwargs)
    os._exit(17)
store._append = exit_before_commit
store.save('thread', {'phase': 'uncommitted'})
"""
            result = subprocess.run(
                [sys.executable, "-c", program, str(SCRIPT_PATH.parent), str(db_path)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 17, result.stderr)
            reopened = AgentCheckpointStore(db_path)
            self.assertEqual(reopened.load_latest("thread"), committed)
            self.assertEqual(reopened.save("thread", {"phase": "restarted"}, expected_step=1)["step"], 2)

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
