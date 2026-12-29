"""The settings for servers. What is missing or too short stops the program (010, NFR-901)."""

from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from store_builder.core.config import Settings
from store_builder.core.logging import redact

LONG = "an-invented-secret-that-is-long-enough"
SHORT = "short-and-secret"


def of(**changes: Any) -> Settings:
    return Settings(_env_file=None, mongodb_uri=SecretStr("mongodb://127.0.0.1/"), **changes)


def test_off_is_normal() -> None:
    settings = of()
    assert settings.hosting_provider == "off" and settings.hosting_problem() == ""


def test_pretended_servers() -> None:
    settings = of(hosting_provider="pretend", hosting_secret=LONG)
    assert settings.hosting_problem() == ""
    of(hosting_provider="pretend", hosting_secret=f"{LONG},{LONG}2")  # while it is changed


@pytest.mark.parametrize("secret", ["", SHORT, f"{LONG},{SHORT}", f"{LONG},", ",".join([LONG] * 3)])
def test_a_missing_or_short_secret(secret: str) -> None:
    with pytest.raises(ValidationError, match="HOSTING_SECRET needs") as wrong:
        of(hosting_provider="pretend", hosting_secret=secret)
    # The first line of the message is ours, and never has the value.
    assert all(SHORT not in one["msg"] for one in wrong.value.errors())


def test_each_of_two_secrets_is_hidden() -> None:
    new, old = "a-new-secret-" + "n" * 32, "an-old-secret-" + "o" * 32
    of(hosting_provider="pretend", hosting_secret=f"{new},{old}")
    for one in (new, old):
        assert redact(f"it was {one}!") == "it was [hidden]!"


def test_real_servers_only_on_the_real_website() -> None:
    with pytest.raises(ValidationError, match="spends real money"):
        of(hosting_provider="hostinger", hosting_secret=LONG)


def test_what_the_worker_needs() -> None:
    changes: dict[str, Any] = {"hosting_provider": "hostinger"}
    assert "HOSTINGER_TOKEN" in of().model_copy(update=changes).hosting_problem()
    changes["hostinger_token"] = SecretStr("invented")
    assert "HOSTING_ADDRESS" in of().model_copy(update=changes).hosting_problem()
    changes |= {"hosting_address": "10.0.0.1", "hosting_version": "1"}
    assert of().model_copy(update=changes).hosting_problem() == ""
