"""Settings read from environment variables (or a local .env file)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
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
    # The stand-in writes example answers without any AI, for development and tests.
    coding_model_provider: Literal["stand_in", "kaggle"] = "stand_in"
    coding_model_url: str = ""
    coding_model_token: SecretStr = SecretStr("")
    job_usage_limit: int = Field(60_000, ge=1_000)  # model tokens, in and out

    # The fake gives invented search results, for development and tests.
    marketplace_provider: Literal["fake", "apish"] = "fake"
    marketplace_url: str = ""
    marketplace_token: SecretStr = SecretStr("")
    # Where the internet can reach this API. A search service fetches the owner's photo from it.
    public_api_url: str = ""

    # The stand-in draws example pictures. Everything else works with pictures turned off.
    image_model_provider: Literal["stand_in", "kaggle", "off"] = "stand_in"
    image_model_url: str = ""
    image_model_token: SecretStr = SecretStr("")

    # Where stores are built and checked. A plain container is only for a developer's computer.
    sandbox_provider: Literal["docker"] = "docker"
    sandbox_image: str = "store-builder-sandbox:dev"
    sandbox_runtime: str = ""  # a stronger container runtime, such as "runsc"

    @property
    def photo_search(self) -> bool:
        return self.marketplace_provider == "fake" or self.public_api_url.startswith("https://")

    @model_validator(mode="after")
    def no_examples_for_customers(self) -> Self:
        if self.app_env == "production" and self.coding_model_provider == "stand_in":
            raise ValueError("Choose a real CODING_MODEL_PROVIDER in production.")
        if self.app_env == "production" and self.marketplace_provider == "fake":
            raise ValueError("Choose a real MARKETPLACE_PROVIDER in production.")
        if self.app_env == "production" and self.image_model_provider == "stand_in":
            raise ValueError("Choose a real IMAGE_MODEL_PROVIDER in production, or off.")
        if self.app_env == "production" and not self.sandbox_runtime:
            raise ValueError("Choose a stronger SANDBOX_RUNTIME in production, such as runsc.")
        return self


class MigrationSettings(BaseSettings):
    """Kept apart so that the API never loads the administrator address."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    mongodb_admin_uri: SecretStr
    mongodb_database: str = "store_builder"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
