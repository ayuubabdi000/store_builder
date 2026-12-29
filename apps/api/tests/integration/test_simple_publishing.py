"""Press "Publish", and get the link: no message to confirm, and no form (009, US3)."""

# ruff: noqa: F401 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI

from store_builder.core.database import LeavingData
from tests.crediting import give_plan, switch_on
from tests.integration.test_deployments import created, deploy, publish, view
from tests.integration.test_without_a_plan import account_of, code, limits
from tests.shop import CONTACT, Shop

OWNER = "owner@example.com"


def forget(shop: Shop, *, contact: bool = False, confirmed: bool = False) -> None:
    async def go() -> None:
        if contact:
            await shop.db["stores"].update_many({}, {"$unset": {"contact": 1}})
        if confirmed:
            await shop.db["users"].update_many({}, {"$unset": {"confirmed_at": 1}})

    shop.call(go)


def credits_on(shop: Shop, *, plan: bool = True, since: datetime | None = None) -> None:
    shop.call(switch_on, shop.db, since)
    if plan:
        shop.call(give_plan, shop.db, account_of(shop))


def contact(shop: Shop) -> dict[str, Any]:
    found: dict[str, Any] = shop.client.get(f"{shop.path}/contact").json()
    return found


def test_nothing_to_confirm_and_nothing_to_fill_in(shop: Shop) -> None:
    version = created(shop)
    forget(shop, contact=True, confirmed=True)
    credits_on(shop)
    before = contact(shop)
    shown = {"name": shop.brand()["name"], "email": OWNER, "phone": "", "whatsapp": False}
    assert before["contact"] is None and before["automatic"] == shown
    assert publish(shop, version)["status"] == "succeeded"
    assert view(shop)["url"]
    # Shoppers read exactly what the owner saw before.
    assert contact(shop)["contact"] == shown and contact(shop)["automatic"] is None


def test_before_the_day_the_address_must_be_confirmed(shop: Shop) -> None:
    version = created(shop)
    forget(shop, contact=True, confirmed=True)
    assert code(deploy(shop, version)) == "not_confirmed"
    credits_on(shop, since=datetime.now(UTC) + timedelta(days=10))  # chosen, and not here yet
    assert code(deploy(shop, version)) == "not_confirmed"
    assert contact(shop)["contact"] is None and not shop.records("deployments")
    shop.call(shop.confirm, OWNER)
    assert deploy(shop, version).status_code == 202  # but never a form
    assert contact(shop)["contact"]["email"] == OWNER


def test_without_a_plan_nobody_publishes_unconfirmed(shop: Shop) -> None:
    """This is what makes a stranger's address rare."""
    version = created(shop)
    forget(shop, contact=True, confirmed=True)
    credits_on(shop, plan=False)
    assert code(deploy(shop, version)) == "no_plan"
    assert not shop.records("deployments") and view(shop)["url"] is None


def test_the_owners_own_contact_stays(shop: Shop) -> None:
    version = created(shop)
    credits_on(shop)
    assert contact(shop)["automatic"] is None
    assert deploy(shop, version).status_code == 202
    assert contact(shop)["contact"] == CONTACT


def test_a_phone_is_never_made_public_by_itself(shop: Shop) -> None:
    """It is only suggested in the form, where the owner sees it."""
    version = created(shop)
    forget(shop, contact=True)
    evc = {"kind": "mobile", "service": "EVC Plus", "number": "+252 61 2345678",
           "name": "Asha Ali", "on": True}  # fmt: skip
    body = {"methods": [evc], "password": "a long test password", "revision": 0}
    assert shop.client.put(f"{shop.path}/selling/methods", json=body).status_code == 200
    assert contact(shop)["suggested"]["phone"] == "+252612345678"
    assert contact(shop)["automatic"]["phone"] == ""
    assert deploy(shop, version).status_code == 202
    assert contact(shop)["contact"]["phone"] == ""


def test_without_a_name_the_owner_is_asked(shop: Shop) -> None:
    version = created(shop)
    forget(shop, contact=True)

    async def shorter() -> None:
        await shop.db["brand_profiles"].update_many({}, {"$set": {"name": "B"}})

    shop.call(shorter)
    assert contact(shop)["automatic"] is None
    assert code(deploy(shop, version)) == "contact_missing"


def test_a_store_that_was_closed_without_a_contact(shop: Shop) -> None:
    version = created(shop)
    publish(shop, version)
    forget(shop, contact=True)
    now = datetime.now(UTC)

    async def late() -> None:
        await shop.db["stores"].update_many({}, {"$set": {"contact_due": now - timedelta(days=1)}})
        await LeavingData(shop.db).close_without_contact(now)

    shop.call(late)
    assert view(shop)["closed_for"] == ["contact"]
    # Opening it again still asks the owner. Nothing is made public in passing.
    assert code(shop.client.post(f"{shop.path}/online")) == "contact_missing"
    assert contact(shop)["contact"] is None


@pytest.mark.parametrize("missing", ["email", "phone"])
def test_real_orders_still_need_both(shop: Shop, missing: str) -> None:
    created(shop)
    credits_on(shop)
    phone = "" if missing == "phone" else "+252 61 2345678"
    saved = shop.client.put(f"{shop.path}/contact", json={**CONTACT, "phone": phone})
    assert saved.status_code == 200
    forget(shop, confirmed=missing == "email")
    found = shop.client.get(f"{shop.path}/selling").json()["missing"]
    assert missing in found and {"email", "phone"} - {missing} not in found
    assert shop.client.post(f"{shop.path}/selling/ask").status_code == 409
