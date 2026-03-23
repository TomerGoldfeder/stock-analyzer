"""
SQLite-backed deduplication of seen jobs.

Schema:
    seen_jobs(job_id TEXT PRIMARY KEY, title TEXT, company TEXT, url TEXT, first_seen TEXT)

Automatically purges entries older than 30 days on init.
"""

import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "seen_jobs.db"
PURGE_AFTER_DAYS = 30


class Deduplicator:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init_db()
        self._purge_old_entries()

    def _init_db(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_jobs (
                job_id     TEXT PRIMARY KEY,
                title      TEXT,
                company    TEXT,
                url        TEXT,
                first_seen TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def _purge_old_entries(self) -> None:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=PURGE_AFTER_DAYS)).isoformat()
        cursor = self._conn.execute(
            "DELETE FROM seen_jobs WHERE first_seen < ?", (cutoff,)
        )
        self._conn.commit()
        if cursor.rowcount:
            logger.info("Purged %d old job entries from DB", cursor.rowcount)

    def is_new(self, job_id: str) -> bool:
        """Return True if this job_id has NOT been seen before."""
        row = self._conn.execute(
            "SELECT 1 FROM seen_jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
        return row is None

    def mark_seen(self, job: dict[str, Any]) -> None:
        """Record a job as seen. Safe to call multiple times (INSERT OR IGNORE)."""
        now = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT OR IGNORE INTO seen_jobs (job_id, title, company, url, first_seen)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                job.get("job_id", ""),
                job.get("title", ""),
                job.get("company", ""),
                job.get("url", ""),
                now,
            ),
        )
        self._conn.commit()

    def filter_new(self, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Return only jobs not previously seen; marks them all as seen."""
        new_jobs = [j for j in jobs if self.is_new(j.get("job_id", ""))]
        for job in new_jobs:
            self.mark_seen(job)
        logger.info(
            "Deduplication: %d total → %d new (skipped %d already-seen)",
            len(jobs),
            len(new_jobs),
            len(jobs) - len(new_jobs),
        )
        return new_jobs

    def close(self) -> None:
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
