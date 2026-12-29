"""The text that sets up another server (010, FR-914, NFR-902)."""

import re
import subprocess
import sys
from ipaddress import IPv4Address
from pathlib import Path
from typing import Any

import pytest

from store_builder.hosting import script
from store_builder.hosting.script import script_for
from store_builder.sandbox.door import secret_of
from store_builder.sandbox.runner import DOOR

SECRET = secret_of("an-invented-root-secret-" + "a" * 20, "server-1")
GOOD: dict[str, Any] = {
    "secret": SECRET,
    "main": IPv4Address("203.0.113.7"),
    "version": "0a1b2c3",
    "most": 6,
}


def test_what_it_holds() -> None:
    text = script_for(**GOOD)
    assert "@" not in text.replace('"$@"', "") and script.PORT == DOOR
    assert text.count(SECRET) == 1 and len(text) < 48_000  # the most that the provider takes
    settings = text.partition("<< 'END_OF_SETTINGS'\n")[2].partition("\nEND_OF_SETTINGS")[0]
    names = [line.partition("=")[0] for line in settings.splitlines()]
    # As in contracts/runner.md, and nothing else (NFR-902).
    assert names == ["RUNNER_SECRET", "SANDBOX_IMAGE", "SANDBOX_RUNTIME", "MOST_SHOPS"]
    assert "SANDBOX_RUNTIME=runsc" in settings and "MOST_SHOPS=6" in settings
    assert "ufw allow proto tcp from 203.0.113.7 to any port 8443" in text
    assert text.count("ufw allow") == 1 and "ufw default deny incoming" in text
    # The way in closes only after everything else has worked, so that it can be repeated.
    assert text.index("ufw --force reset") > text.index("docker run -d")


@pytest.mark.parametrize(
    "wrong",
    [
        {"secret": ""}, {"secret": "short"}, {"secret": "x" * 64}, {"secret": SECRET + "\nA=1"},
        {"version": ""}, {"version": "1; reboot"}, {"version": "$(reboot)"}, {"version": "1\n2"},
        {"version": "-1"}, {"most": 0}, {"most": 51},
    ],
)  # fmt: skip
def test_nothing_else_gets_into_the_shell(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        script_for(**{**GOOD, **wrong})


@pytest.mark.skipif(sys.platform == "win32", reason="its bash is not a real one")
def test_a_shell_can_read_it() -> None:
    done = subprocess.run(
        ["bash", "-n"],  # noqa: S607
        input=script_for(**GOOD).encode(),
        capture_output=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr


def test_who_gets_the_secret_between_servers() -> None:
    """What calls another server or makes its script. Never what controls Docker."""
    text = (Path(__file__).parents[4] / "infra/server/compose.yaml").read_text("utf-8")
    parts = re.split(r"^  (store-builder-[a-z]+):$", text.partition("\nservices:\n")[2], flags=re.M)
    found = {
        name for name, part in zip(parts[1::2], parts[2::2], strict=True) if "*hosting" in part
    }
    assert found == {"store-builder-api", "store-builder-worker", "store-builder-shops"}
    assert text.count("HOSTING_SECRET: ") == 1


def test_only_the_worker_gets_the_key_that_spends_money() -> None:
    """NFR-901. Also not in a part that several programs share."""
    text = (Path(__file__).parents[4] / "infra/server/compose.yaml").read_text("utf-8")
    shared, _, programs = text.partition("\nservices:\n")
    assert "HOSTINGER_TOKEN" not in shared and text.count("HOSTINGER_TOKEN: ") == 1
    parts = re.split(r"^  (store-builder-[a-z]+):$", programs, flags=re.M)
    has = [n for n, p in zip(parts[1::2], parts[2::2], strict=True) if "HOSTINGER_TOKEN" in p]
    assert has == ["store-builder-worker"]
