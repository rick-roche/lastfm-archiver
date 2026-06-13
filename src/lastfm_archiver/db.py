from __future__ import annotations

import sqlite3
from importlib.resources import files
from pathlib import Path


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize(conn: sqlite3.Connection) -> None:
    schema = files("lastfm_archiver").joinpath("schema.sql").read_text()
    conn.executescript(schema)
    conn.execute(
        "INSERT OR REPLACE INTO sync_state (key, value, updated_at_utc) VALUES ('schema_version', '1', datetime('now'))"
    )
    conn.commit()
