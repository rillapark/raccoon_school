"""SQLite access: runs, events and artifacts."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL,
    request     TEXT NOT NULL,
    status      TEXT NOT NULL,
    cost_usd    REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
    id        TEXT PRIMARY KEY,
    ts        TEXT NOT NULL,
    run_id    TEXT NOT NULL,
    agent     TEXT NOT NULL,
    action    TEXT NOT NULL,
    target    TEXT,
    summary   TEXT NOT NULL,
    tokens    INTEGER,
    cost_usd  REAL
);
CREATE INDEX IF NOT EXISTS idx_events_run ON events(run_id, ts);
CREATE TABLE IF NOT EXISTS artifacts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL,
    agent        TEXT NOT NULL,
    content      TEXT NOT NULL,
    review       TEXT,
    approved_by  TEXT NOT NULL,
    note_path    TEXT,
    created_at   TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    """Thread-safe: parallel graph branches write through one connection."""

    def __init__(self, path: Path | str = ":memory:") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)

    def _execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    # runs
    def create_run(self, run_id: str, request: str) -> None:
        self._execute(
            "INSERT INTO runs (id, created_at, request, status) VALUES (?, ?, ?, ?)",
            (run_id, _now(), request, "running"),
        )

    def update_run(self, run_id: str, *, status: str, cost_usd: float) -> None:
        self._execute(
            "UPDATE runs SET status = ?, cost_usd = ? WHERE id = ?",
            (status, cost_usd, run_id),
        )

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._query("SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,))

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        rows = self._query("SELECT * FROM runs WHERE id = ?", (run_id,))
        return rows[0] if rows else None

    # events
    def save_event(self, event: dict[str, Any]) -> None:
        self._execute(
            "INSERT INTO events (id, ts, run_id, agent, action, target, summary, tokens, cost_usd)"
            " VALUES (:id, :ts, :run_id, :agent, :action, :target, :summary, :tokens, :cost_usd)",
            event,  # type: ignore[arg-type]
        )

    def list_events(self, run_id: str) -> list[dict[str, Any]]:
        return self._query(
            "SELECT * FROM events WHERE run_id = ? ORDER BY ts, rowid", (run_id,)
        )

    # artifacts
    def save_artifact(
        self,
        *,
        run_id: str,
        agent: str,
        content: dict[str, Any],
        review: dict[str, Any] | None,
        approved_by: str,
        note_path: str | None,
    ) -> None:
        self._execute(
            "INSERT INTO artifacts (run_id, agent, content, review, approved_by, note_path, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                agent,
                json.dumps(content, ensure_ascii=False),
                json.dumps(review, ensure_ascii=False) if review else None,
                approved_by,
                note_path,
                _now(),
            ),
        )

    def list_artifacts(self, run_id: str) -> list[dict[str, Any]]:
        return self._query("SELECT * FROM artifacts WHERE run_id = ? ORDER BY id", (run_id,))

    def close(self) -> None:
        with self._lock:
            self._conn.close()
