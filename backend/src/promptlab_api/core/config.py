from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application-level configuration."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="PROMPTLAB_",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "PromptLab"

    # Temporary bootstrap configuration.
    # Will eventually be replaced by persisted provider connections.
    provider_base_url: AnyHttpUrl = "https://api.openai.com/v1"

    provider_api_key: SecretStr | None = None

    provider_model: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    provider_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        le=300,
    )

    provider_max_tokens_parameter: Literal[
        "max_tokens",
        "max_completion_tokens",
    ] = "max_tokens"


@lru_cache
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()
