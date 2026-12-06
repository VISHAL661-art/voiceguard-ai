"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized, validated runtime configuration for VoiceGuard AI."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "VoiceGuard AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "sqlite:///./voiceguard_local.db"
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)

    # Google Gemini API
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)

    # Evaluation Engine
    evaluation_mode: Literal["auto", "hybrid", "mock", "rule_only"] = "auto"
    confidence_review_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    multi_violation_bonus: int = Field(default=5, ge=0, le=20)

    # Batch & Concurrency
    batch_size: int = Field(default=50, ge=1, le=1000)
    max_concurrency: int = Field(default=5, ge=1, le=50)

    # Security & API
    cors_origins: str = (
        "http://localhost:5173,http://localhost:3000,"
        "http://127.0.0.1:5173,http://127.0.0.1:3000"
    )
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    rate_limit_per_minute: int = Field(default=120, ge=10, le=10000)

    # Startup Seeding
    auto_seed_policies: bool = True
    auto_seed_sample_data: bool = True
    auto_seed_sample_limit: int = Field(default=50, ge=0, le=1000)

    @field_validator("gemini_api_key", mode="before")
    @classmethod
    def strip_api_key(cls, value: str | None) -> str:
        return (value or "").strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key != "your_gemini_api_key_here")

    @property
    def effective_evaluation_mode(self) -> Literal["hybrid", "mock", "rule_only"]:
        if self.evaluation_mode == "auto":
            return "hybrid" if self.has_gemini_key else "mock"
        if self.evaluation_mode == "hybrid" and not self.has_gemini_key:
            return "mock"
        return self.evaluation_mode

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
