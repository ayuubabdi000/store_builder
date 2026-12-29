"""Test and real payments are apart, and no secret is ever shown (007, FR-614, NFR-601)."""

from typing import Any

import pytest

from store_builder.app import create_app
from store_builder.core.config import Settings

LIVE = "crypt_" + "a" * 30
TEST = "test_" + "b" * 30
REAL: dict[str, Any] = {
    "app_env": "production",
    "coding_model_provider": "compatible",
    "marketplace_provider": "apish",
    "image_model_provider": "off",
    "deployment_provider": "off",
    "sandbox_runtime": "runsc",
    "workspace_origin": "https://store.example",
    "preview_origin": "https://previews.example",
    "preview_signing_secret": "x" * 32,
}
COPY = {**REAL, "test_copy": "on", "workspace_origin": "https://copy.store.example"}


def settings(base: dict[str, Any], **more: Any) -> Settings:
    given = {"_env_file": None, "mongodb_uri": "mongodb://x", **base, **more}
    return Settings(**given)


def chain(kind: str, key: str, **more: Any) -> dict[str, Any]:
    return {
        "payment_provider": "chainpayments",
        "chainpayments_environment": kind,
        "chainpayments_api_key": key,
        **more,
    }


def test_what_fits() -> None:
    assert settings({}).payment_provider == "off"
    assert settings(REAL, **chain("live", LIVE)).coins == [("tron", "usdt"), ("polygon", "usdc")]
    assert settings({}, **chain("test", TEST, chainpayments_coins=" ETH/USDC ")).coins == [
        ("eth", "usdc")
    ]
    assert settings(COPY, payment_provider="pretend").payment_provider == "pretend"
    assert settings({}, payment_provider="pretend").payment_provider == "pretend"


@pytest.mark.parametrize(
    ("base", "more", "says"),
    [
        (REAL, {"payment_provider": "pretend"}, "PAYMENT_PROVIDER"),
        (REAL, chain("test", TEST), "ENVIRONMENT"),
        (REAL, chain("live", TEST), "API_KEY"),
        (REAL, chain("live", ""), "API_KEY"),
        (COPY, chain("live", LIVE), "ENVIRONMENT"),
        ({}, chain("live", LIVE), "ENVIRONMENT"),
        ({}, chain("test", LIVE), "API_KEY"),
        ({}, chain("test", TEST, chainpayments_coins="btc/btc"), "COINS"),
        ({}, chain("test", TEST, chainpayments_coins="tron/usdc"), "COINS"),
        ({}, chain("test", TEST, chainpayments_coins=""), "COINS"),
    ],
)
def test_what_does_not(base: dict[str, Any], more: dict[str, Any], says: str) -> None:
    with pytest.raises(ValueError, match=says) as problem:
        settings(base, **more)
    assert LIVE not in str(problem.value) and TEST not in str(problem.value)


@pytest.mark.parametrize("secret", ["", "short"])
def test_without_a_signing_secret_nothing_starts(secret: str) -> None:
    given = settings({}, **chain("test", TEST), chainpayments_webhook_secret=secret)
    with pytest.raises(ValueError, match="WEBHOOK_SECRET"):
        create_app(given)
