"""Pytest configuration.

The database path is set before the application modules import settings so each
test run starts from a clean, isolated index.
"""

from __future__ import annotations

import os
from pathlib import Path

TEST_DB = Path(__file__).parent / "test_knowledge.db"
os.environ["KB_DB_PATH"] = str(TEST_DB)
os.environ["LLM_ENABLED"] = "false"

import pytest  # noqa: E402

from app.db import init_db, session  # noqa: E402
from app.ingestion.service import ingest_fixtures  # noqa: E402
from app.retrieval.index import invalidate_cache  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_index():
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(TEST_DB) + suffix)
        if candidate.exists():
            candidate.unlink()
    init_db()
    ingest_fixtures()
    invalidate_cache()
    yield
    import gc

    gc.collect()
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(TEST_DB) + suffix)
        if candidate.exists():
            try:
                candidate.unlink()
            except PermissionError:
                pass
