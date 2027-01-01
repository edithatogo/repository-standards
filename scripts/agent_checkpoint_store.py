#!/usr/bin/env python3
"""Stdlib SQLite checkpoint/resume store for multi-run Layer B agent workflows.

Inspired by LangGraph's SqliteSaver/interrupt/resume contract with zero external
dependencies. Safe for concurrent readers via WAL mode and canonical JSON hashing.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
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


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "thread_id": row["thread_id"],
        "step": row["step"],
        "status": row["status"],
        "state": json.loads(row["state_json"]),
        "state_sha256": row["state_sha256"],
        "interrupt_reason": row["interrupt_reason"],
        "interrupt_payload": (
            json.loads(row["interrupt_payload_json"])
            if row["interrupt_payload_json"] is not None
            else None
        ),
        "created_at": row["created_at"],
    }


class AgentCheckpointStore:
    """Monotonic, hash-verified SQLite checkpoint store keyed by thread_id."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _append(
        self,
        conn: sqlite3.Connection,
        thread_id: str,
        state: dict[str, Any],
        *,
        status: str,
        interrupt_reason: str | None = None,
        interrupt_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not thread_id.strip():
            raise ValueError("thread_id must be non-empty")
        if not isinstance(state, dict):
            raise ValueError("state must be a JSON object")
        row = conn.execute(
            "SELECT COALESCE(MAX(step), 0) AS max_step FROM checkpoints WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
        next_step = int(row["max_step"]) + 1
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

    def save(self, thread_id: str, state: dict[str, Any], *, status: str = "active") -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                out = self._append(conn, thread_id, state, status=status)
                conn.execute("COMMIT")
                return out
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def load_latest(self, thread_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT thread_id, step, status, state_json, state_sha256,
                       interrupt_reason, interrupt_payload_json, created_at
                FROM checkpoints
                WHERE thread_id = ?
                ORDER BY step DESC
                LIMIT 1
                """,
                (thread_id,),
            ).fetchone()
        return _row_to_dict(row) if row is not None else None

    def list_history(self, thread_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        with self._connect() as conn:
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
    ) -> dict[str, Any]:
        if not reason.strip():
            raise ValueError("interrupt reason must be non-empty")
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT state_json FROM checkpoints WHERE thread_id = ? ORDER BY step DESC LIMIT 1",
                    (thread_id,),
                ).fetchone()
                base_state = json.loads(row["state_json"]) if row is not None else {}
                out = self._append(
                    conn,
                    thread_id,
                    base_state,
                    status="interrupted",
                    interrupt_reason=reason,
                    interrupt_payload=payload,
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
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    """
                    SELECT step, status, state_json FROM checkpoints
                    WHERE thread_id = ?
                    ORDER BY step DESC
                    LIMIT 1
                    """,
                    (thread_id,),
                ).fetchone()
                if row is None or row["status"] != "interrupted":
                    current = row["status"] if row is not None else "missing"
                    raise ValueError(f"Cannot resume thread {thread_id!r} from status {current!r}")
                merged_state = dict(json.loads(row["state_json"]))
                if payload is not None:
                    merged_state.update(payload)
                out = self._append(conn, thread_id, merged_state, status="resumed")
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    store = AgentCheckpointStore(args.db)
    if args.command == "save":
        out = store.save(args.thread_id, _parse_json_obj(args.state), status=args.status)
    elif args.command == "load":
        out = store.load_latest(args.thread_id)
    elif args.command == "interrupt":
        payload = _parse_json_obj(args.payload) if args.payload is not None else None
        out = store.interrupt(args.thread_id, args.reason, payload=payload)
    elif args.command == "resume":
        payload = _parse_json_obj(args.payload) if args.payload is not None else None
        out = store.resume(args.thread_id, payload=payload)
    else:
        out = store.list_history(args.thread_id, limit=args.limit)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
