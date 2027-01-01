"""Settings read from environment variables (or a local .env file)."""

from email.utils import parseaddr
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from store_builder.core.logging import hide

LOCAL_SECRET = "local-only-preview-secret"  # noqa: S105 (refused in production)
# What ChainPayments documents, as far as it is worth about one dollar. So an
# amount can be compared with the price exactly.
STABLE_COINS = {
    *((chain, token) for chain in ("eth", "sol", "bsc", "polygon") for token in ("usdc", "usdt")),
    ("tron", "usdt"),
}
ENV_FILE = Path(__file__).resolve().parents[5] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "development"
    # The copy on which new versions are tried (infra/copy). Everything on it is invented.
    test_copy: Literal["on", "off"] = "off"
    # A secret because the address contains a password.
    mongodb_uri: SecretStr
    mongodb_database: str = "store_builder"
    workspace_origin: str = "http://localhost:3000"
    # Who may create an account, with commas between them. Everyone, if this is empty.
    allowed_emails: str = ""
    # How messages are sent to owners. "pretend" writes them into a folder, for tests. "smtp" is
    # what nearly every email service offers. Port 465 is safe from the start, others with STARTTLS.
    mail_provider: Literal["off", "pretend", "smtp", "lettr"] = "off"
    mail_folder: str = ""
    mail_host: str = ""
    mail_port: int = Field(587, ge=1, le=65_535)
    mail_user: str = ""
    mail_password: SecretStr = SecretStr("")
    mail_from: str = ""
    lettr_key: SecretStr = SecretStr("")  # only for the worker
    # Lettr proves with it that a report about an email is from Lettr. Only the API needs it.
    mail_reports_password: SecretStr = SecretStr("")
    # What the plan at Lettr allows for everybody together. 0 is no limit.
    mail_per_day: int = Field(100, ge=0)
    mail_per_month: int = Field(3_000, ge=0)
    # Off until the operator switches them on, who then also decides about each store.
    newsletters: Literal["on", "off"] = "off"
    # Lets the watcher see which part has stopped. Others learn only that something has.
    watch_key: SecretStr = SecretStr("")
    backup_sign: str = ""  # a file that changes with every good backup
    languages: str = "en"  # "en,so" shows the Somali texts too
    # The version of the terms and privacy texts that the operator has approved. While it is empty,
    # nobody sees or agrees to them.
    terms_version: str = Field("", max_length=40)
    # Whether stores can take real orders at all. The operator still decides about each store.
    real_orders: Literal["on", "off"] = "off"
    # The email address of the operator's own account. It has no limits, and opens the overview.
    operator_account: str = ""
    # Shared with the operator's authenticator app. Without it there is no overview.
    operator_secret: SecretStr = SecretStr("")
    # Half of what the codes of the second step are made of. A new value ends all of them. Without
    # it, nobody can switch one on.
    account_secret: SecretStr = SecretStr("")
    owner_limits: Literal["on", "off"] = "on"
    # How owners can pay for their plan, beside paying the operator by hand (007). "pretend" has an
    # invented page, for development and the test copy.
    payment_provider: Literal["off", "pretend", "chainpayments"] = "off"
    chainpayments_environment: Literal["test", "live"] = "test"
    chainpayments_api_key: SecretStr = SecretStr("")
    # Only the API needs it. Without it, no message is ever believed.
    chainpayments_webhook_secret: SecretStr = SecretStr("")
    chainpayments_coins: str = "tron/usdt,polygon/usdc"
    worker_concurrency: int = Field(2, ge=1, le=20)
    # The stand-in writes example answers without any AI, for development and tests.
    # "compatible" is any service that uses OpenAI's request format. Only that one needs the
    # model's name, and its limit of requests a minute (0 is no limit).
    coding_model_provider: Literal["stand_in", "kaggle", "compatible"] = "stand_in"
    coding_model_url: str = ""
    coding_model_token: SecretStr = SecretStr("")
    coding_model_name: str = ""
    coding_model_per_minute: int = Field(0, ge=0, le=6_000)
    # Requests at the same time. More than worker_concurrency hardly helps.
    coding_model_at_once: int = Field(1, ge=1, le=20)
    # "auto" asks the service to hold itself to the form of an answer, and stops if it cannot.
    coding_model_format: Literal["auto", "off"] = "auto"
    job_usage_limit: int = Field(60_000, ge=1_000)  # model tokens, in and out
    # Work on a store's design reads and writes whole files, so it needs more.
    design_usage_limit: int = Field(250_000, ge=1_000)

    # The fake gives invented search results, for development and tests.
    marketplace_provider: Literal["fake", "apish"] = "fake"
    marketplace_url: str = ""
    marketplace_token: SecretStr = SecretStr("")
    # Where the internet can reach this API. Published stores read their products from it, and a
    # search service fetches the owner's photo.
    public_api_url: str = ""

    # The stand-in draws example pictures. Everything else works with pictures turned off.
    # Only "kaggle" needs an address, and only "cloudflare" needs the account's ID.
    image_model_provider: Literal["stand_in", "kaggle", "cloudflare", "off"] = "stand_in"
    image_model_url: str = ""
    image_model_account: str = ""
    image_model_token: SecretStr = SecretStr("")

    # An AI that can look at owners' photos. Only a service that does not learn from them may be
    # here. "cloudflare" uses the account and the token of the pictures. With "off", owners type
    # names themselves.
    seeing_model_provider: Literal["stand_in", "cloudflare", "off"] = "off"

    # Where stores are built and checked. A plain container is only for a developer's computer.
    # "runner" asks the program in sandbox/runner.py, so that only that one controls Docker.
    sandbox_provider: Literal["docker", "runner"] = "docker"
    sandbox_runner: str = "127.0.0.1:8002"
    sandbox_image: str = "store-builder-sandbox:dev"
    sandbox_runtime: str = ""  # a stronger container runtime, such as "runsc"

    # The fake publishes nothing, for development and tests. "server" shows stores with the program
    # in deployments/gateway.py. "off" says that it is not set up yet.
    deployment_provider: Literal["fake", "server", "off"] = "fake"
    # Each store gets its own address below the first one. The second is the same program, reached
    # from inside the server.
    # Whether stores can have web addresses of their own. The web server has to pass them on first.
    own_addresses: Literal["on", "off"] = "off"
    # "on" remembers finished pages and photos for a moment, so that many visitors cost little
    # (015). Only the program that shows stores reads it. "off" is exactly as before.
    traffic: Literal["on", "off"] = "off"
    shops_origin: str = "http://shops.localhost:8003"
    shops_address: str = "http://127.0.0.1:8003"

    # Each preview gets its own address below this one, apart from the workspace and its cookies.
    preview_origin: str = "http://preview.localhost:8001"
    preview_signing_secret: SecretStr = SecretStr(LOCAL_SECRET)

    @property
    def photo_search(self) -> bool:
        return self.marketplace_provider == "fake" or self.public_api_url.startswith("https://")

    def may_join(self, email: str) -> bool:
        allowed = {one.strip().lower() for one in self.allowed_emails.split(",") if one.strip()}
        return not allowed or email.lower() in allowed

    @model_validator(mode="after")
    def secrets_stay_out_of_logs(self) -> Self:
        for value in dict(self).values():
            if isinstance(value, SecretStr):
                secret = value.get_secret_value()
                hide(secret, urlsplit(secret).password or "" if "://" in secret else "")
        hide(*self.hosting_secret.get_secret_value().split(","))  # each of the two alone
        return self

    def mail_problem(self) -> str:
        """What is missing for sending. Only the worker sends, so only it looks."""
        needed = {
            "smtp": ("mail_host", "mail_user", "mail_password", "mail_from"),
            "pretend": ("mail_folder",),
            "lettr": ("lettr_key", "mail_from"),
        }
        for name in needed.get(self.mail_provider, ()):
            value = getattr(self, name)
            if not (value.get_secret_value() if isinstance(value, SecretStr) else value):
                return f"Set {name.upper()} for MAIL_PROVIDER={self.mail_provider}."
        if self.mail_provider == "lettr":
            # A sandbox key sends everything to the operator. A real one reaches real people.
            real_website = self.app_env == "production" and self.test_copy == "off"
            key = self.lettr_key.get_secret_value()
            if not key.startswith("lttr_") or key.startswith("lttr_sandbox_") == real_website:
                kind = "a real key, and no sandbox key" if real_website else "a sandbox key"
                return f"LETTR_KEY must be {kind} here."
            if "@" not in parseaddr(self.mail_from)[1]:
                return "MAIL_FROM must be an address, like Store Builder <hello@your-domain>."
        return ""

    @property
    def mail_limits(self) -> tuple[int, int]:
        """Of a day and of a month. Other services count for themselves."""
        if self.mail_provider != "lettr":
            return 0, 0
        return self.mail_per_day, self.mail_per_month

    @property
    def coins(self) -> list[tuple[str, str]]:
        """Networks and coins that owners can pay with."""
        given = [one.strip().lower() for one in self.chainpayments_coins.split(",")]
        return [(one.partition("/")[0], one.partition("/")[2]) for one in given if one]

    # Servers for stores (010). "pretend" has invented servers and prices, and buys nothing.
    hosting_provider: Literal["off", "pretend", "hostinger"] = "off"
    hostinger_token: SecretStr = SecretStr("")  # only for the worker
    # Between our servers. While it is being changed: the new one, a comma, and the old one.
    hosting_secret: SecretStr = SecretStr("")
    hosting_address: str = ""  # of the main server, the only one that other servers answer
    hosting_version: str = ""  # of the finished programs that a new server gets

    @model_validator(mode="after")
    def hosting_is_safe(self) -> Self:
        """The errors name the setting, and never its value."""
        real_website = self.app_env == "production" and self.test_copy == "off"
        if self.hosting_provider == "pretend" and real_website:
            raise ValueError("HOSTING_PROVIDER=pretend shows servers that do not exist.")
        if self.hosting_provider == "hostinger" and not real_website:
            raise ValueError("HOSTING_PROVIDER=hostinger spends real money. Only the real website.")
        secrets = self.hosting_secret.get_secret_value().split(",")
        if self.hosting_provider != "off" and (len(secrets) > 2 or min(map(len, secrets)) < 32):
            raise ValueError("HOSTING_SECRET needs at least 32 characters, or two such values.")
        return self

    def hosting_problem(self) -> str:
        """What is missing for reaching the provider. Only the worker does, so only it looks."""
        if self.hosting_provider == "hostinger":
            if not self.hostinger_token.get_secret_value():
                return "Set HOSTINGER_TOKEN for HOSTING_PROVIDER=hostinger."
            for name in ("hosting_address", "hosting_version"):
                if not getattr(self, name):
                    return f"Set {name.upper()} for HOSTING_PROVIDER=hostinger."
        return ""

    @model_validator(mode="after")
    def test_and_real_payments_are_apart(self) -> Self:
        """The errors name the setting, and never its value."""
        real_website = self.app_env == "production" and self.test_copy == "off"
        if self.payment_provider == "pretend" and real_website:
            raise ValueError("PAYMENT_PROVIDER=pretend would give plans away in production.")
        if self.payment_provider != "chainpayments":
            return self
        live = self.chainpayments_environment == "live"
        if live != real_website:
            raise ValueError(
                "CHAINPAYMENTS_ENVIRONMENT must be live on the real website, and test elsewhere."
            )
        begins = "crypt_" if live else "test_"
        if not self.chainpayments_api_key.get_secret_value().startswith(begins):
            raise ValueError(f"CHAINPAYMENTS_API_KEY must begin with {begins} here.")
        if not self.coins or not set(self.coins) <= STABLE_COINS:
            raise ValueError("CHAINPAYMENTS_COINS has a coin that is not offered.")
        return self

    def message_problem(self) -> str:
        """What is missing for believing messages. Only the API gets them, so only it looks."""
        secret = self.chainpayments_webhook_secret.get_secret_value()
        if self.payment_provider == "chainpayments" and len(secret) < 32:
            return "CHAINPAYMENTS_WEBHOOK_SECRET needs at least 32 characters."
        return ""

    @model_validator(mode="after")
    def no_examples_for_customers(self) -> Self:
        host = urlsplit(self.workspace_origin).hostname or ""
        if self.test_copy == "on" and not host.startswith("copy."):
            raise ValueError("TEST_COPY is only for an address that begins with copy.")
        # The test copy has invented people only, and no key of any service.
        serves = self.app_env == "production" and self.test_copy == "off"
        if serves and self.coding_model_provider == "stand_in":
            raise ValueError("Choose a real CODING_MODEL_PROVIDER in production.")
        if serves and self.coding_model_provider == "kaggle":
            raise ValueError(
                "CODING_MODEL_PROVIDER=kaggle is only for tests: its license forbids business."
            )
        if serves and self.marketplace_provider == "fake":
            raise ValueError("Choose a real MARKETPLACE_PROVIDER in production.")
        if serves and self.image_model_provider == "stand_in":
            raise ValueError("Choose a real IMAGE_MODEL_PROVIDER in production, or off.")
        if serves and self.seeing_model_provider == "stand_in":
            raise ValueError("Choose a real SEEING_MODEL_PROVIDER in production, or off.")
        if serves and self.deployment_provider == "fake":
            raise ValueError("Choose a real DEPLOYMENT_PROVIDER in production, or off.")
        if serves and self.mail_provider == "pretend":
            raise ValueError("Choose a real MAIL_PROVIDER in production, or off.")
        if self.app_env == "production" and not self.sandbox_runtime:
            raise ValueError("Choose a stronger SANDBOX_RUNTIME in production, such as runsc.")
        return self

    @model_validator(mode="after")
    def previews_are_apart(self) -> Self:
        preview, workspace = urlsplit(self.preview_origin), urlsplit(self.workspace_origin)
        shops = urlsplit(self.shops_origin)
        if not preview.hostname or preview.hostname == workspace.hostname:
            raise ValueError("PREVIEW_ORIGIN needs another host name than WORKSPACE_ORIGIN.")
        if not shops.hostname or shops.hostname in (preview.hostname, workspace.hostname):
            raise ValueError("SHOPS_ORIGIN needs a host name of its own.")
        if 0 < len(self.mail_reports_password.get_secret_value()) < 32:
            raise ValueError("MAIL_REPORTS_PASSWORD needs at least 32 characters.")
        if 0 < len(self.account_secret.get_secret_value()) < 32:
            raise ValueError("ACCOUNT_SECRET needs at least 32 characters.")
        if self.app_env == "production":
            if self.deployment_provider == "server" and shops.scheme != "https":
                raise ValueError("SHOPS_ORIGIN must use https in production.")
            secret = self.preview_signing_secret.get_secret_value()
            if preview.scheme != "https":
                raise ValueError("PREVIEW_ORIGIN must use https in production.")
            if secret == LOCAL_SECRET or len(secret) < 32:
                raise ValueError("Set a PREVIEW_SIGNING_SECRET of at least 32 characters.")
        return self


class MigrationSettings(BaseSettings):
    """Kept apart so that the API never loads the administrator address."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    mongodb_admin_uri: SecretStr
    mongodb_database: str = "store_builder"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
