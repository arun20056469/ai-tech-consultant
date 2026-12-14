"""SQLite persistence for transcripts, projects and change logs."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS transcripts (
    transcript_id TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    content       TEXT NOT NULL,
    source        TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    project_id             TEXT PRIMARY KEY,
    name                   TEXT NOT NULL,
    baseline_transcript_id TEXT,
    state                  TEXT NOT NULL DEFAULT '{}',
    estimate               TEXT NOT NULL DEFAULT '{}',
    proposal_md            TEXT NOT NULL DEFAULT '',
    approval_status        TEXT NOT NULL DEFAULT 'draft',
    approved_by            TEXT,
    approved_at            TEXT,
    created_at             TEXT NOT NULL,
    updated_at             TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS change_logs (
    change_id              TEXT PRIMARY KEY,
    project_id             TEXT NOT NULL,
    followup_transcript_id TEXT NOT NULL,
    diff                   TEXT NOT NULL,
    created_at             TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_change_project ON change_logs(project_id);

CREATE TABLE IF NOT EXISTS analysis_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT,
    action     TEXT NOT NULL,
    detail     TEXT NOT NULL DEFAULT '{}',
    latency_ms REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_settings().db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


@contextmanager
def session(db_path: Path | None = None):
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with session(db_path) as conn:
        conn.executescript(SCHEMA)


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def loads(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default
