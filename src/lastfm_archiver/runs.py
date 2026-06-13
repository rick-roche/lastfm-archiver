from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .util import run_timestamp, utc_now_iso


@dataclass
class RunStats:
    sync_run_id: str
    mode: str
    started_at_utc: str
    api_calls: int = 0
    raw_files_written: int = 0
    records_fetched: int = 0
    records_inserted: int = 0
    records_updated: int = 0
    records_skipped: int = 0


def start_run(conn: sqlite3.Connection, mode: str) -> RunStats:
    started = utc_now_iso()
    stats = RunStats(sync_run_id=run_timestamp(), mode=mode, started_at_utc=started)
    conn.execute(
        "INSERT INTO sync_runs (sync_run_id, mode, started_at_utc, status) VALUES (?, ?, ?, 'running')",
        (stats.sync_run_id, mode, started),
    )
    conn.commit()
    return stats


def finish_run(conn: sqlite3.Connection, stats: RunStats, status: str, error_message: str | None = None) -> None:
    conn.execute(
        """
        UPDATE sync_runs SET finished_at_utc = ?, status = ?, api_calls = ?, raw_files_written = ?,
          records_fetched = ?, records_inserted = ?, records_updated = ?, records_skipped = ?, error_message = ?
        WHERE sync_run_id = ?
        """,
        (
            utc_now_iso(), status, stats.api_calls, stats.raw_files_written, stats.records_fetched,
            stats.records_inserted, stats.records_updated, stats.records_skipped, error_message, stats.sync_run_id,
        ),
    )
    conn.commit()


def set_state(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO sync_state (key, value, updated_at_utc) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at_utc = excluded.updated_at_utc",
        (key, value, utc_now_iso()),
    )


def get_state(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM sync_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def print_summary(stats: RunStats, status: str) -> None:
    print(f"Run ID: {stats.sync_run_id}")
    print(f"Mode: {stats.mode}")
    print(f"Status: {status}")
    print(f"API calls: {stats.api_calls}")
    print(f"Raw files written: {stats.raw_files_written}")
    print(f"Records fetched: {stats.records_fetched}")
    print(f"Records inserted: {stats.records_inserted}")
    print(f"Records updated: {stats.records_updated}")
    print(f"Records skipped: {stats.records_skipped}")
