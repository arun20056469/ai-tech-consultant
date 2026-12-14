"""Configuration for the Meeting-to-SOW service."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "meeting-to-sow"
    version: str = "1.0.0"
    db_path: Path = field(default_factory=lambda: Path(os.getenv("MTS_DB_PATH", str(APP_DIR / "data" / "meeting.db"))))
    transcripts_dir: Path = field(
        default_factory=lambda: Path(os.getenv("TRANSCRIPTS_DIR", str(APP_DIR / "fixtures" / "transcripts")))
    )
    knowledge_base_url: str = field(
        default_factory=lambda: os.getenv("KNOWLEDGE_API_BASE_URL", "http://localhost:8000")
    )
    knowledge_api_key: str | None = field(default_factory=lambda: os.getenv("KNOWLEDGE_API_KEY") or None)
    knowledge_timeout: float = field(default_factory=lambda: float(os.getenv("KNOWLEDGE_TIMEOUT_SECONDS", "12")))
    api_key: str | None = field(default_factory=lambda: os.getenv("SOW_API_KEY") or None)
    anthropic_api_key: str | None = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY") or None)
    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"))
    llm_enabled: bool = field(default_factory=lambda: _bool("LLM_ENABLED", True))
    cors_origins: str = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "*"))
    max_transcript_chars: int = field(default_factory=lambda: int(os.getenv("MAX_TRANSCRIPT_CHARS", "400000")))

    @property
    def llm_active(self) -> bool:
        return bool(self.llm_enabled and self.anthropic_api_key)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
