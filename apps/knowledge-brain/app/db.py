"""SQLite persistence layer.

A single-file database keeps the capstone runnable with one command and makes
the demo reproducible. The storage surface is deliberately narrow (a handful of
tables behind small functions) so the same schema can be moved to PostgreSQL +
pgvector later without rewriting callers.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    article_id   TEXT NOT NULL,
    version      INTEGER NOT NULL,
    url          TEXT NOT NULL,
    title        TEXT NOT NULL,
    canonical_url TEXT,
    content_hash TEXT NOT NULL,
    active       INTEGER NOT NULL DEFAULT 1,
    source       TEXT,
    first_seen   TEXT NOT NULL,
    last_seen    TEXT NOT NULL,
    PRIMARY KEY (article_id, version)
);
CREATE INDEX IF NOT EXISTS idx_articles_url ON articles(url);
CREATE INDEX IF NOT EXISTS idx_articles_active ON articles(active);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id     TEXT PRIMARY KEY,
    article_id   TEXT NOT NULL,
    version      INTEGER NOT NULL,
    kind         TEXT NOT NULL DEFAULT 'text',
    section      TEXT,
    ordinal      INTEGER NOT NULL,
    text         TEXT NOT NULL,
    embedding    TEXT NOT NULL,
    token_count  INTEGER NOT NULL,
    image_url    TEXT,
    image_description TEXT,
    content_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_chunks_article ON chunks(article_id, version);

CREATE TABLE IF NOT EXISTS images (
    image_id     TEXT PRIMARY KEY,
    article_id   TEXT NOT NULL,
    version      INTEGER NOT NULL,
    url          TEXT NOT NULL,
    alt          TEXT,
    description  TEXT,
    status       TEXT NOT NULL,
    content_hash TEXT,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_images_article ON images(article_id, version);

CREATE TABLE IF NOT EXISTS jobs (
    job_id       TEXT PRIMARY KEY,
    status       TEXT NOT NULL,
    source       TEXT NOT NULL,
    summary      TEXT NOT NULL DEFAULT '{}',
    started_at   TEXT NOT NULL,
    finished_at  TEXT,
    error        TEXT
);

CREATE TABLE IF NOT EXISTS job_items (
    job_id       TEXT NOT NULL,
    url          TEXT NOT NULL,
    status       TEXT NOT NULL,
    detail       TEXT,
    updated_at   TEXT NOT NULL,
    PRIMARY KEY (job_id, url)
);

CREATE TABLE IF NOT EXISTS feedback (
    feedback_id  TEXT PRIMARY KEY,
    question     TEXT NOT NULL,
    answer       TEXT,
    rating       TEXT,
    correction   TEXT,
    status       TEXT NOT NULL DEFAULT 'open',
    citations    TEXT NOT NULL DEFAULT '[]',
    request_id   TEXT,
    created_at   TEXT NOT NULL,
    resolved_at  TEXT
);

CREATE TABLE IF NOT EXISTS escalations (
    escalation_id TEXT PRIMARY KEY,
    question      TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'open',
    expert_answer TEXT,
    request_id    TEXT,
    created_at    TEXT NOT NULL,
    resolved_at   TEXT
);

CREATE TABLE IF NOT EXISTS query_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id   TEXT NOT NULL,
    question     TEXT NOT NULL,
    status       TEXT NOT NULL,
    confidence   REAL NOT NULL,
    latency_ms   REAL NOT NULL,
    citations    INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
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
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(db_path: Path | None = None) -> None:
    with session(db_path) as conn:
        conn.executescript(SCHEMA)


@contextmanager
def session(db_path: Path | None = None):
    """Open a connection, commit on success and always close it."""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def bump_index_version(conn: sqlite3.Connection) -> None:
    current = conn.execute("SELECT value FROM meta WHERE key='index_version'").fetchone()
    value = int(current["value"]) + 1 if current else 1
    conn.execute(
        "INSERT INTO meta(key, value) VALUES('index_version', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (str(value),),
    )


def get_index_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value FROM meta WHERE key='index_version'").fetchone()
    return int(row["value"]) if row else 0


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def json_loads(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default
