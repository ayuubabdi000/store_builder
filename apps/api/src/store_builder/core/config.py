"""Settings read from environment variables (or a local .env file)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY = Path(__file__).resolve().parents[5]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY / ".env", extra="ignore", hide_input_in_errors=True
    )

    app_env: Literal["development", "test", "production"] = "development"
    # A secret because a hosted database address contains a password.
    mongodb_uri: SecretStr = SecretStr("mongodb://127.0.0.1:27018/?directConnection=true")
    mongodb_database: str = "store_builder"
    workspace_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
