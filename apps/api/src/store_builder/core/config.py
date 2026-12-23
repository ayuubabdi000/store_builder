"""Settings read from environment variables (or a local .env file)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[5] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "development"
    # A secret because the address contains a password.
    mongodb_uri: SecretStr
    mongodb_database: str = "store_builder"
    workspace_origin: str = "http://localhost:3000"
    worker_concurrency: int = Field(2, ge=1, le=20)


class MigrationSettings(BaseSettings):
    """Kept apart so that the API never loads the administrator address."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    mongodb_admin_uri: SecretStr
    mongodb_database: str = "store_builder"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
