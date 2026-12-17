from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import Run, RunStatus, Verdict

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  event_id TEXT PRIMARY KEY,
  pipeline_id TEXT NOT NULL,
  build_id TEXT NOT NULL,
  log TEXT NOT NULL DEFAULT '',
  verdict TEXT,
  category TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL,
  next_retry_at REAL,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_due ON runs(status, next_retry_at);
"""


class Store:
    def __init__(self, path: str = "ci_retry.db") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> Run:
        return Run(
            event_id=row["event_id"],
            pipeline_id=row["pipeline_id"],
            build_id=row["build_id"],
            log=row["log"],
            verdict=Verdict(row["verdict"]) if row["verdict"] else None,
            category=row["category"],
            attempts=row["attempts"],
            status=RunStatus(row["status"]),
            next_retry_at=row["next_retry_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def insert_ignore(self, run: Run) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO runs "
            "(event_id, pipeline_id, build_id, log, verdict, category, attempts,"
            " status, next_retry_at, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run.event_id,
                run.pipeline_id,
                run.build_id,
                run.log,
                run.verdict.value if run.verdict else None,
                run.category,
                run.attempts,
                run.status.value,
                run.next_retry_at,
                run.created_at,
                run.updated_at,
            ),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def update(self, run: Run) -> None:
        self.conn.execute(
            "UPDATE runs SET verdict=?, category=?, attempts=?, status=?,"
            " next_retry_at=?, updated_at=? WHERE event_id=?",
            (
                run.verdict.value if run.verdict else None,
                run.category,
                run.attempts,
                run.status.value,
                run.next_retry_at,
                run.updated_at,
                run.event_id,
            ),
        )
        self.conn.commit()

    def get(self, event_id: str) -> Run | None:
        row = self.conn.execute(
            "SELECT * FROM runs WHERE event_id=?", (event_id,)
        ).fetchone()
        return self._row_to_run(row) if row else None

    def list_runs(self, limit: int = 100) -> list[Run]:
        rows = self.conn.execute(
            "SELECT * FROM runs ORDER BY created_at DESC, event_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_run(r) for r in rows]

    def due(self, now: float) -> list[Run]:
        rows = self.conn.execute(
            "SELECT * FROM runs WHERE status=? AND next_retry_at IS NOT NULL"
            " AND next_retry_at<=? ORDER BY next_retry_at",
            (RunStatus.SCHEDULED.value, now),
        ).fetchall()
        return [self._row_to_run(r) for r in rows]
