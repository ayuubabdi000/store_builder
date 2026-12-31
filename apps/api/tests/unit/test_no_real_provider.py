"""No test can reach the real Hostinger, whatever somebody writes by mistake (010, NFR-904)."""

import httpx
import pytest

from tests.conftest import RealProvider

HOSTS = ("developers.hostinger.com", "api.hostinger.com", "hostinger.com", "app.lettr.com")


def test_the_real_address_cannot_be_reached() -> None:
    for host in HOSTS:
        with pytest.raises(RealProvider):
            httpx.get(f"https://{host}/api/vps/v1/virtual-machines")


async def test_nor_in_the_other_way_that_programs_ask() -> None:
    for host in HOSTS:
        async with httpx.AsyncClient() as client:
            with pytest.raises(RealProvider):
                await client.post(f"https://{host}/api/vps/v1/virtual-machines", json={})
