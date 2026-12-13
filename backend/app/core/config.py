from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Atri EMS - Employee Management System"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dhanraj_ops"
    test_database_url: str = ""

    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-change-before-production-32chars",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)

    backend_cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    seed_org_name: str = "Atri Demo Organization"
    seed_super_admin_email: str = "admin@atriems.local"
    seed_super_admin_password: str = "ChangeMeNow!123"
    seed_super_admin_name: str = "Super Admin"

    storage_backend: str = "local"
    upload_dir: str = "storage/uploads"
    max_upload_size_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)

    # Automation & Timezone (Phase 7)
    business_timezone: str = "Asia/Kolkata"
    automation_scheduler_enabled: bool = True
    automation_tick_seconds: int = Field(default=60, ge=5, le=3600)

    # Optional SMTP Email Channel (disabled unless smtp_host & smtp_from_email are configured)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    # Local AI Assistant - Ollama (Phase 8)
    ai_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_timeout_seconds: float = Field(default=60.0, ge=5.0, le=300.0)

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
