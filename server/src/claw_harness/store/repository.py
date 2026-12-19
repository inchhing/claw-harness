"""SQLite persistence for threads, messages, runs and protocol events."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from claw_harness.store.models import EventRecord, RunRecord, Thread


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class SQLiteStore:
    """Single-file SQLite repository. All gateway state is persisted here."""

    def __init__(self, path: str) -> None:
        self.path = path
        if path != ":memory:":
            parent = Path(path).parent
            if str(parent):
                parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON")
            if path != ":memory:":
                self._conn.execute("PRAGMA journal_mode = WAL")
            self._conn.execute("PRAGMA busy_timeout = 5000")
            self._create_schema()
            self._conn.execute("PRAGMA user_version = 1")
            self._conn.commit()

    def _create_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS threads (
                id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                run_id TEXT,
                seq INTEGER NOT NULL,
                role TEXT NOT NULL,
                message_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (thread_id, id),
                UNIQUE (thread_id, seq)
            );
            CREATE INDEX IF NOT EXISTS idx_messages_thread_seq ON messages(thread_id, seq);

            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
                status TEXT NOT NULL,
                protocol_version TEXT,
                input_json TEXT NOT NULL,
                error_code TEXT,
                error_message TEXT,
                usage_json TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_runs_thread_status ON runs(thread_id, status);

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                seq INTEGER NOT NULL,
                type TEXT NOT NULL,
                event_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (run_id, seq)
            );
            CREATE INDEX IF NOT EXISTS idx_events_run_seq ON events(run_id, seq);
            """
        )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _thread_from_row(self, row: sqlite3.Row) -> Thread:
        return Thread(
            id=row["id"],
            title=row["title"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _run_from_row(self, row: sqlite3.Row) -> RunRecord:
        return RunRecord(
            id=row["id"],
            thread_id=row["thread_id"],
            status=row["status"],
            protocol_version=row["protocol_version"],
            input_json=row["input_json"],
            error_code=row["error_code"],
            error_message=row["error_message"],
            usage_json=row["usage_json"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
        )

    # ------------------------------------------------------------------
    # Threads
    # ------------------------------------------------------------------

    def create_thread(self, thread_id: str, title: str | None = None) -> Thread:
        now = utc_now()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO threads(id, title, created_at, updated_at) VALUES(?, ?, ?, ?)",
                (thread_id, title, now, now),
            )
        return Thread(id=thread_id, title=title, created_at=now, updated_at=now)

    def get_thread(self, thread_id: str) -> Thread | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, title, created_at, updated_at FROM threads WHERE id = ?",
                (thread_id,),
            ).fetchone()
        return self._thread_from_row(row) if row is not None else None

    def list_threads(self) -> list[Thread]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, title, created_at, updated_at FROM threads ORDER BY created_at ASC"
            ).fetchall()
        return [self._thread_from_row(row) for row in rows]

    def delete_thread(self, thread_id: str) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute("DELETE FROM threads WHERE id = ?", (thread_id,))
            return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def _next_message_seq(self, thread_id: str) -> int:
        row = self._conn.execute(
            "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM messages WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
        return int(row["max_seq"]) + 1

    def upsert_messages(self, thread_id: str, run_id: str | None, messages: list[Any]) -> None:
        if not messages:
            return
        now = utc_now()
        with self._lock, self._conn:
            for message in messages:
                message_id = str(getattr(message, "id"))
                role = str(getattr(message, "role"))
                payload = message.model_dump_json(by_alias=True)
                existing = self._conn.execute(
                    "SELECT seq FROM messages WHERE thread_id = ? AND id = ?",
                    (thread_id, message_id),
                ).fetchone()
                if existing is not None:
                    self._conn.execute(
                        """
                        UPDATE messages
                        SET role = ?, message_json = ?, run_id = COALESCE(?, run_id)
                        WHERE thread_id = ? AND id = ?
                        """,
                        (role, payload, run_id, thread_id, message_id),
                    )
                else:
                    seq = self._next_message_seq(thread_id)
                    self._conn.execute(
                        """
                        INSERT INTO messages(thread_id, id, run_id, seq, role, message_json, created_at)
                        VALUES(?, ?, ?, ?, ?, ?, ?)
                        """,
                        (thread_id, message_id, run_id, seq, role, payload, now),
                    )
                self._conn.execute(
                    "UPDATE threads SET updated_at = ? WHERE id = ?",
                    (now, thread_id),
                )

    def list_messages(self, thread_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT message_json FROM messages WHERE thread_id = ? ORDER BY seq ASC",
                (thread_id,),
            ).fetchall()
        return [json.loads(row["message_json"]) for row in rows]

    # ------------------------------------------------------------------
    # Runs
    # ------------------------------------------------------------------

    def create_run(
        self,
        run_id: str,
        thread_id: str,
        protocol_version: str | None,
        input_json: str,
    ) -> RunRecord:
        now = utc_now()
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO runs(
                    id, thread_id, status, protocol_version, input_json, created_at, started_at
                ) VALUES(?, ?, 'running', ?, ?, ?, ?)
                """,
                (run_id, thread_id, protocol_version, input_json, now, now),
            )
        return RunRecord(
            id=run_id,
            thread_id=thread_id,
            status="running",
            protocol_version=protocol_version,
            input_json=input_json,
            error_code=None,
            error_message=None,
            usage_json=None,
            created_at=now,
            started_at=now,
            finished_at=None,
        )

    def get_run(self, run_id: str) -> RunRecord | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, thread_id, status, protocol_version, input_json,
                       error_code, error_message, usage_json,
                       created_at, started_at, finished_at
                FROM runs WHERE id = ?
                """,
                (run_id,),
            ).fetchone()
        return self._run_from_row(row) if row is not None else None

    def get_active_run(self, thread_id: str) -> RunRecord | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, thread_id, status, protocol_version, input_json,
                       error_code, error_message, usage_json,
                       created_at, started_at, finished_at
                FROM runs
                WHERE thread_id = ? AND status = 'running'
                ORDER BY created_at DESC LIMIT 1
                """,
                (thread_id,),
            ).fetchone()
        return self._run_from_row(row) if row is not None else None

    def finish_run(
        self,
        run_id: str,
        status: str,
        *,
        error_code: str | None = None,
        error_message: str | None = None,
        usage_json: str | None = None,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE runs
                SET status = ?, error_code = ?, error_message = ?, usage_json = ?, finished_at = ?
                WHERE id = ?
                """,
                (status, error_code, error_message, usage_json, utc_now(), run_id),
            )

    def mark_running_runs_interrupted(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE runs
                SET status = 'failed',
                    error_code = 'INTERNAL_ERROR',
                    error_message = 'Server restarted while run was active.',
                    finished_at = ?
                WHERE status = 'running'
                """,
                (utc_now(),),
            )

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    def append_event(
        self,
        thread_id: str,
        run_id: str,
        seq: int,
        event_type: str,
        event_json: str,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO events(thread_id, run_id, seq, type, event_json, created_at)
                VALUES(?, ?, ?, ?, ?, ?)
                """,
                (thread_id, run_id, seq, event_type, event_json, utc_now()),
            )

    def list_events(self, run_id: str) -> list[EventRecord]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT id, thread_id, run_id, seq, type, event_json, created_at
                FROM events WHERE run_id = ? ORDER BY seq ASC
                """,
                (run_id,),
            ).fetchall()
        return [
            EventRecord(
                id=row["id"],
                thread_id=row["thread_id"],
                run_id=row["run_id"],
                seq=row["seq"],
                type=row["type"],
                event_json=row["event_json"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
