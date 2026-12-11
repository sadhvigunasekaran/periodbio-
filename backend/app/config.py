"""Application settings loaded exclusively from environment variables / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "PeriodBio API"
    app_env: Literal["development", "test", "production"] = "development"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Persistence backend: "supabase" (Phase 3+) or "sqlite" (isolated dev/test)
    db_backend: Literal["sqlite", "supabase"] = "sqlite"
    local_dev_db_path: Path = Path("./data/periodbio_dev.db")
    test_db_path: Path = Path("./data/periodbio_test.db")

    # Supabase credentials (never hardcoded)
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_jwt_secret: str = ""

    # Groq BioPulse AI (backend-only)
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_url: str = "https://api.groq.com/openai/v1/chat/completions"
    groq_timeout_seconds: float = Field(default=60.0, ge=5.0, le=120.0)
    groq_max_completion_tokens: int = Field(default=4096, ge=256, le=16384)
    groq_reasoning_effort: Literal["low", "medium", "high"] = "low"

    # Rate limiting (sliding window per user/IP)
    rate_limit_enabled: bool = True
    rate_limit_general_per_minute: int = Field(default=120, ge=1, le=10000)
    rate_limit_biopulse_per_minute: int = Field(default=15, ge=1, le=1000)
    rate_limit_auth_per_minute: int = Field(default=20, ge=1, le=1000)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def active_sqlite_path(self) -> Path:
        return self.test_db_path if self.app_env == "test" else self.local_dev_db_path


@lru_cache
def get_settings() -> Settings:
    return Settings()
