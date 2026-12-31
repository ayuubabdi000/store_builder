"""Settings for sending (013, FR-1206, FR-1222, FR-1234)."""

import re
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from store_builder.core.config import Settings

SERVER = Path(__file__).resolve().parents[4] / "infra" / "server" / "compose.yaml"
REAL, SANDBOX = "lttr_" + "r" * 40, "lttr_sandbox_" + "s" * 40
FROM = "Store Builder <hello@store.example>"


def of(**more: Any) -> Settings:
    given: dict[str, Any] = {"_env_file": None, "app_env": "test", "mongodb_uri": "mongodb://x"}
    return Settings(**{**given, "mail_provider": "lettr", "mail_from": FROM, **more})


def real_website(**more: Any) -> Settings:
    return of(
        app_env="production",
        workspace_origin="https://store.example",
        preview_origin="https://preview.store.example",
        shops_origin="https://shops.store.example",
        preview_signing_secret="p" * 32,
        coding_model_provider="compatible",
        marketplace_provider="apish",
        image_model_provider="off",
        deployment_provider="server",
        sandbox_runtime="runsc",
        **more,
    )


def test_a_test_key_and_a_real_one_are_apart() -> None:
    assert of(lettr_key=SANDBOX).mail_problem() == ""
    assert real_website(lettr_key=REAL).mail_problem() == ""
    for wrong in (of(lettr_key=REAL), real_website(lettr_key=SANDBOX), of(lettr_key="other")):
        assert wrong.mail_problem().startswith("LETTR_KEY must be")
        assert "rrrr" not in wrong.mail_problem() and "ssss" not in wrong.mail_problem()
    assert "LETTR_KEY" in of().mail_problem()
    assert "MAIL_FROM" in of(lettr_key=SANDBOX, mail_from="").mail_problem()
    assert "MAIL_FROM" in of(lettr_key=SANDBOX, mail_from="Store Builder").mail_problem()


def test_limits_are_only_those_of_lettr() -> None:
    assert of().mail_limits == (100, 3_000)
    assert of(mail_per_day=0, mail_per_month=50_000).mail_limits == (0, 50_000)
    assert of(mail_provider="smtp").mail_limits == (0, 0)


def test_the_password_for_reports() -> None:
    of(mail_reports_password="p" * 32)
    with pytest.raises(ValidationError, match="MAIL_REPORTS_PASSWORD needs"):
        of(mail_reports_password="short")


def test_newsletters_are_off() -> None:
    assert of().newsletters == "off"


def test_only_the_worker_has_the_key() -> None:
    programs = re.split(r"(?m)^  (?=store-builder-[a-z]+:$)", SERVER.read_text("utf-8"))
    named = {part.split(":")[0]: part for part in programs[1:]}
    assert [name for name, part in named.items() if "LETTR_KEY" in part] == ["store-builder-worker"]
    assert "LETTR_KEY" not in programs[0]  # what all programs get
    assert [n for n, part in named.items() if "MAIL_REPORTS_PASSWORD" in part] == [
        "store-builder-api"
    ]
