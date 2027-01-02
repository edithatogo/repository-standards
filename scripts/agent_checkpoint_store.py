#!/usr/bin/env python3
"""Stdlib SQLite checkpoint/resume store for multi-run Layer B agent workflows.

WAL transactions serialize local appends. Supply expected_step when a write is
based on a previously read state. Digests cover canonical state, not metadata,
source authority or rollback protection. This is not a remote durable journal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS checkpoints (
    thread_id TEXT NOT NULL,
    step INTEGER NOT NULL,
    status TEXT NOT NULL,
    state_json TEXT NOT NULL,
    state_sha256 TEXT NOT NULL,
    interrupt_reason TEXT,
    interrupt_payload_json TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (thread_id, step)
);
"""

TRANSITIONS = {
    None: {"active", "completed"},
    "active": {"active", "completed", "interrupted"},
    "resumed": {"active", "completed", "interrupted"},
    "interrupted": {"resumed"},
    "completed": set(),
}


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    if _sha256_text(row["state_json"]) != row["state_sha256"]:
        raise ValueError("checkpoint state digest mismatch")
    state = json.loads(row["state_json"])
    if not isinstance(state, dict) or _canonical_json(state) != row["state_json"]:
        raise ValueError("checkpoint state must be a canonical JSON object")
    if type(row["step"]) is not int or row["step"] < 1 or row["status"] not in TRANSITIONS:
        raise ValueError("invalid checkpoint step or status")
    payload = json.loads(row["interrupt_payload_json"]) if row["interrupt_payload_json"] is not None else None
    if payload is not None and (not isinstance(payload, dict)
                                or _canonical_json(payload) != row["interrupt_payload_json"]):
        raise ValueError("checkpoint interrupt payload must be a canonical JSON object")
    reason = row["interrupt_reason"]
    if row["status"] == "interrupted":
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("checkpoint interrupt reason must be non-empty")
    elif reason is not None or payload is not None:
        raise ValueError("unexpected checkpoint interrupt fields")
    return {
        "thread_id": row["thread_id"],
        "step": row["step"],
        "status": row["status"],
        "state": state,
        "state_sha256": row["state_sha256"],
        "interrupt_reason": reason,
        "interrupt_payload": payload,
        "created_at": row["created_at"],
    }


class AgentCheckpointStore:
    """Local serial appends with verified state and optional stale-write refusal.

    Existing canonical records remain readable. Unsupported statuses or invalid
    records are rejected without repair or migration. Completed threads are final;
    only resume() can advance an interrupted thread. Use a new thread for new work.
    """

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            conn.executescript(SCHEMA_SQL)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _latest(self, conn: sqlite3.Connection, thread_id: str) -> dict[str, Any] | None:
        if not isinstance(thread_id, str) or not thread_id.strip():
            raise ValueError("thread_id must be non-empty")
        row = conn.execute(
            "SELECT * FROM checkpoints WHERE thread_id = ? ORDER BY step DESC LIMIT 1", (thread_id,)
        ).fetchone()
        return _row_to_dict(row) if row is not None else None

    def _append(
        self,
        conn: sqlite3.Connection,
        thread_id: str,
        state: dict[str, Any],
        *,
        status: str,
        interrupt_reason: str | None = None,
        interrupt_payload: dict[str, Any] | None = None,
        expected_step: int | None = None,
    ) -> dict[str, Any]:
        if not isinstance(state, dict):
            raise ValueError("state must be a JSON object")
        if interrupt_payload is not None and not isinstance(interrupt_payload, dict):
            raise ValueError("interrupt payload must be a JSON object")
        latest = self._latest(conn, thread_id)
        current_step = latest["step"] if latest is not None else 0
        if expected_step is not None:
            if type(expected_step) is not int or expected_step < 0:
                raise ValueError("expected_step must be a non-negative integer")
            if expected_step != current_step:
                raise ValueError("checkpoint step changed")
        previous_status = latest["status"] if latest is not None else None
        if status not in TRANSITIONS[previous_status]:
            raise ValueError("invalid checkpoint transition")
        next_step = current_step + 1
        state_json = _canonical_json(state)
        state_sha256 = _sha256_text(state_json)
        payload_json = _canonical_json(interrupt_payload) if interrupt_payload is not None else None
        created_at = _now_iso()
        conn.execute(
            """
            INSERT INTO checkpoints (
                thread_id, step, status, state_json, state_sha256,
                interrupt_reason, interrupt_payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                thread_id,
                next_step,
                status,
                state_json,
                state_sha256,
                interrupt_reason,
                payload_json,
                created_at,
            ),
        )
        return {
            "thread_id": thread_id,
            "step": next_step,
            "status": status,
            "state": state,
            "state_sha256": state_sha256,
            "interrupt_reason": interrupt_reason,
            "interrupt_payload": interrupt_payload,
            "created_at": created_at,
        }

    def save(
        self, thread_id: str, state: dict[str, Any], *, status: str = "active", expected_step: int | None = None,
    ) -> dict[str, Any]:
        if status not in ("active", "completed"):
            raise ValueError("save status must be active or completed")
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                out = self._append(conn, thread_id, state, status=status, expected_step=expected_step)
                conn.execute("COMMIT")
                return out
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def load_latest(self, thread_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            return self._latest(conn, thread_id)

    def list_history(self, thread_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT thread_id, step, status, state_json, state_sha256,
                       interrupt_reason, interrupt_payload_json, created_at
                FROM checkpoints
                WHERE thread_id = ?
                ORDER BY step DESC
                LIMIT ?
                """,
                (thread_id, limit),
            ).fetchall()
        return [_row_to_dict(row) for row in rows]

    def interrupt(
        self,
        thread_id: str,
        reason: str,
        payload: dict[str, Any] | None = None,
        *,
        expected_step: int | None = None,
    ) -> dict[str, Any]:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("interrupt reason must be non-empty")
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                latest = self._latest(conn, thread_id)
                base_state = latest["state"] if latest is not None else {}
                out = self._append(
                    conn,
                    thread_id,
                    base_state,
                    status="interrupted",
                    interrupt_reason=reason,
                    interrupt_payload=payload,
                    expected_step=expected_step,
                )
                conn.execute("COMMIT")
                return out
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def resume(
        self,
        thread_id: str,
        payload: dict[str, Any] | None = None,
        *,
        expected_step: int | None = None,
    ) -> dict[str, Any]:
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("resume payload must be a JSON object")
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                latest = self._latest(conn, thread_id)
                if latest is None or latest["status"] != "interrupted":
                    raise ValueError("cannot resume a thread that is not interrupted")
                merged_state = dict(latest["state"])
                if payload is not None:
                    merged_state.update(payload)
                out = self._append(conn, thread_id, merged_state, status="resumed", expected_step=expected_step)
                conn.execute("COMMIT")
                return out
            except Exception:
                conn.execute("ROLLBACK")
                raise


def _parse_json_obj(raw: str) -> dict[str, Any]:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SQLite checkpoint/resume store for agent workflows.")
    parser.add_argument("--db", type=Path, required=True, help="Path to SQLite checkpoint database")
    sub = parser.add_subparsers(dest="command", required=True)

    save_p = sub.add_parser("save")
    save_p.add_argument("--thread-id", required=True)
    save_p.add_argument("--state", required=True, help="JSON object string")
    save_p.add_argument("--status", default="active")

    load_p = sub.add_parser("load")
    load_p.add_argument("--thread-id", required=True)

    intr_p = sub.add_parser("interrupt")
    intr_p.add_argument("--thread-id", required=True)
    intr_p.add_argument("--reason", required=True)
    intr_p.add_argument("--payload", default=None, help="Optional JSON object string")

    res_p = sub.add_parser("resume")
    res_p.add_argument("--thread-id", required=True)
    res_p.add_argument("--payload", default=None, help="Optional JSON object string")

    hist_p = sub.add_parser("history")
    hist_p.add_argument("--thread-id", required=True)
    hist_p.add_argument("--limit", type=int, default=50)
    for writer in (save_p, intr_p, res_p):
        writer.add_argument("--expected-step", type=int, help="Require this prior step; zero requires no prior state")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    store = AgentCheckpointStore(args.db)
    if args.command == "save":
        out = store.save(args.thread_id, _parse_json_obj(args.state), status=args.status, expected_step=args.expected_step)
    elif args.command == "load":
        out = store.load_latest(args.thread_id)
    elif args.command == "interrupt":
        payload = _parse_json_obj(args.payload) if args.payload is not None else None
        out = store.interrupt(args.thread_id, args.reason, payload=payload, expected_step=args.expected_step)
    elif args.command == "resume":
        payload = _parse_json_obj(args.payload) if args.payload is not None else None
        out = store.resume(args.thread_id, payload=payload, expected_step=args.expected_step)
    else:
        out = store.list_history(args.thread_id, limit=args.limit)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
