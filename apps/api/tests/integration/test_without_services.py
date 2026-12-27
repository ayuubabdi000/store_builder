"""Each outside service is switched off, and everything else goes on (NFR-306)."""

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import SecretStr

from store_builder.marketplace.base import SearchUnavailable
from store_builder.models_gateway.coding import ModelReply, ModelRequest, ModelUnavailable
from store_builder.models_gateway.stand_in import StandInModel
from tests.integration.test_deployments import publish
from tests.integration.test_provisioning import build
from tests.integration.test_storefront_api import approve
from tests.shop import API, CONTACT, Shop

ACCOUNT = {"email": "owner@example.com", "password": "a long test password"}


class NoSearch:
    name = "off"

    async def search_text(self, *_: Any, **__: Any) -> Any:
        raise SearchUnavailable("off")

    search_image = get_details = search_text


class NoTexts(StandInModel):
    async def generate(self, request: ModelRequest) -> ModelReply:
        raise ModelUnavailable("off")


def switch_off(shop: Shop, service: str) -> Any:
    """Returns the text model that the worker then has."""
    settings = shop.app.state.settings
    if service == "email":
        settings.mail_provider = "off"
    elif service == "alarm":
        settings.watch_key = SecretStr("")
    elif service == "pictures":
        settings.image_model_provider = "off"
        shop.images = None
    elif service == "search":
        shop.search = NoSearch()
    return NoTexts() if service == "texts" else None


@pytest.mark.parametrize("service", ["email", "alarm", "texts", "pictures", "search"])
def test_everything_else_goes_on(shop: Shop, service: str) -> None:
    shop.app.state.settings.mail_provider = "pretend"
    shop.app.state.settings.watch_key = SecretStr("watcher")
    shop.make_products()
    approve(shop)
    assert build(shop)["status"] == "succeeded"
    client = shop.client
    model = switch_off(shop, service)

    # The work that needs the service fails in plain words, and nothing is lost.
    products = shop.records("products")
    if service == "texts":
        asked = shop.post("jobs", {"kind": "edit_store", "request": "Make the buttons square"})
        assert asked.status_code == 202, asked.text
        assert shop.work(model)["error"]["code"] == "model_unavailable"
    elif service == "pictures":
        assert shop.post("images", {"kind": "hero"}).status_code == 409
    elif service == "search":
        assert shop.post("product-searches", {"words": "candle"}).status_code == 202
        assert shop.work(StandInModel())["error"]["code"] == "search_unavailable"
    elif service == "email":
        assert client.post(f"{API}/auth/confirm").status_code == 409
    assert shop.records("products") == products

    # The owner can still sign in, write, publish, close, download, and leave.
    assert client.post(f"{API}/auth/sign-out").status_code == 204
    assert client.post(f"{API}/auth/sign-in", json=ACCOUNT).status_code == 200
    assert client.put(f"{shop.path}/contact", json=CONTACT).status_code == 200
    version = client.get(f"{shop.path}/versions").json()[0]
    assert publish(shop, version["id"])["status"] == "succeeded"
    assert shop.post("offline").json() == {"closed_for": ["owner"]}
    assert shop.post("online").json() == {"closed_for": []}
    password = {"password": ACCOUNT["password"]}
    assert client.post(f"{API}/account/download", json=password).status_code == 200
    due = client.post(f"{API}/account/deletion", json=password).json()["delete_at"]
    assert datetime.fromisoformat(due) > datetime.now(UTC)
    assert client.delete(f"{API}/account/deletion").json() == {"delete_at": None}
    assert client.get("/health").status_code == 200
