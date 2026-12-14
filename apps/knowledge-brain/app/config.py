"""Runtime configuration for the Knowledge Brain.

All settings are environment driven so the same image runs locally, in CI and
on the demo host. Nothing is required for the offline mode: when no Anthropic
key is present the service answers extractively from retrieved evidence.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_DIR.parent.parent


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "knowledge-brain"
    version: str = "1.0.0"

    db_path: Path = field(default_factory=lambda: Path(os.getenv("KB_DB_PATH", str(APP_DIR / "data" / "knowledge.db"))))
    fixtures_dir: Path = field(
        default_factory=lambda: Path(os.getenv("KNOWLEDGE_FIXTURES_DIR", str(APP_DIR / "fixtures" / "helpcenter")))
    )

    anthropic_api_key: str | None = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY") or None)
    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"))
    llm_enabled: bool = field(default_factory=lambda: _bool("LLM_ENABLED", True))

    embedding_dim: int = field(default_factory=lambda: int(os.getenv("EMBEDDING_DIM", "256")))
    top_k_default: int = field(default_factory=lambda: int(os.getenv("TOP_K_DEFAULT", "6")))
    min_coverage: float = field(default_factory=lambda: float(os.getenv("MIN_EVIDENCE_COVERAGE", "0.34")))
    min_score: float = field(default_factory=lambda: float(os.getenv("MIN_EVIDENCE_SCORE", "0.16")))

    crawl_user_agent: str = field(
        default_factory=lambda: os.getenv("CRAWL_USER_AGENT", "AI-Tech-Consultant-Capstone/1.0")
    )
    crawl_max_concurrency: int = field(default_factory=lambda: int(os.getenv("CRAWL_MAX_CONCURRENCY", "2")))
    crawl_delay_seconds: float = field(default_factory=lambda: float(os.getenv("CRAWL_DELAY_SECONDS", "1.5")))
    crawl_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("CRAWL_TIMEOUT_SECONDS", "20")))
    crawl_max_retries: int = field(default_factory=lambda: int(os.getenv("CRAWL_MAX_RETRIES", "3")))

    api_key: str | None = field(default_factory=lambda: os.getenv("KNOWLEDGE_API_KEY") or None)
    cors_origins: str = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "*"))

    @property
    def llm_active(self) -> bool:
        return bool(self.llm_enabled and self.anthropic_api_key)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
