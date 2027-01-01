"""The traffic test must never touch the real website (015, FR-1423)."""

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

FILE = Path(__file__).resolve().parents[4] / "tests" / "load" / "run.py"


@pytest.fixture(scope="module")
def load() -> Any:
    spec = importlib.util.spec_from_file_location("load_run", FILE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["load_run"] = module  # its dataclasses look themselves up
    spec.loader.exec_module(module)
    return module


COPY = {"status": "ok", "copy": True}


@pytest.mark.parametrize(
    "address",
    [
        "http://bee.shops.localhost:8203",
        "http://127.0.0.1:8003",
        "https://bee.shops.store.test",
        "https://bee.shops.copy.store.example.com",
    ],
)
def test_a_copy_that_says_so_is_measured(load: Any, address: str) -> None:
    load.check(address, COPY)
    for says in ({"status": "ok"}, {}, {"copy": "yes"}, {"copy": False}):
        with pytest.raises(load.Refused, match="does not say"):
            load.check(address, says)


@pytest.mark.parametrize(
    "address",
    [
        "https://bee.shops.garaadcommerce.tech",
        "https://store.garaadcommerce.tech",
        "https://example.com",
        "https://localhost.example.com",
        "https://mycopy.example.com",
        "https://notlocalhost",
        "https://example.com/copy",
        "https://copy@example.com",
        "",
    ],
)
def test_any_other_address_is_refused_whatever_it_says(load: Any, address: str) -> None:
    with pytest.raises(load.Refused, match="is not the address"):
        load.check(address, COPY)


def test_when_a_step_counts_as_held(load: Any) -> None:
    def step(**more: Any) -> Any:
        return load.Step(10, **{"times": [0.1] * 100, "good": 100, "took": 10.0, **more})

    assert step().held
    assert not step(times=[0.1] * 90 + [3.5] * 10).held  # too slow
    assert not step(line=2).held and not step(busy=2).held and not step(wrong=2).held
    assert not step(took=20.0).held  # fewer came than should
