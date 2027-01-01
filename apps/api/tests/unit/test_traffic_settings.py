"""The switch for remembering pages (015, FR-1412, FR-1425)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from store_builder.core.config import Settings

ANY = "mongodb://x"
SERVER = Path(__file__).resolve().parents[4] / "infra" / "server" / "compose.yaml"


def test_it_is_off_until_somebody_switches_it_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRAFFIC", raising=False)
    assert Settings(_env_file=None, mongodb_uri=ANY).traffic == "off"
    assert Settings(_env_file=None, mongodb_uri=ANY, traffic="on").traffic == "on"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, mongodb_uri=ANY, traffic="maybe")


def test_only_the_program_that_shows_stores_gets_it() -> None:
    text = SERVER.read_text("utf-8")
    assert text.count("TRAFFIC: ${TRAFFIC:-off}") == 1
    shops = text.partition("\n  store-builder-shops:")[2].partition("\n  store-builder-runner:")[0]
    assert "TRAFFIC: ${TRAFFIC:-off}" in shops
