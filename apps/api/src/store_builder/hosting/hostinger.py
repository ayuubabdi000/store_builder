"""Hostinger (https://developers.hostinger.com).

Written from its official description 11.2.0. Not checked against live answers yet (T870, T871).
Only the calls in specs/010-automatic-hosting/contracts/hostinger.md are used. Its key could remove
every server of the operator, so nothing in here can remove, stop, or reset one.
"""

import re
from collections.abc import Callable
from datetime import datetime
from typing import Any

import httpx

from store_builder.hosting.base import (
    Done,
    Machine,
    Offer,
    ProviderAway,
    ProviderRefused,
    Purchase,
    Subscription,
    Unclear,
)
from store_builder.hosting.script import PORT

# Fixed, so that no setting can send the key to somebody else.
ADDRESS = "https://developers.hostinger.com"
VPS, BILLING = "/api/vps/v1", "/api/billing/v1"
TIMEOUT = 30.0
LONGEST_ORDER = 90.0  # an answer that we do not wait for costs somebody a look into the account
SHORT_WAIT, LONGEST_WAIT = 60.0, 300.0
MOST_SCRIPT = 48_000  # bytes
MOST_PAGES = 100
FIREWALL = "store-builder"
ID = re.compile(r"[\w-]{1,100}", re.ASCII)
GOES_ON = ("completed", "pending", "processing", "payment_initiated", "awaiting_payment")
FAILED = ("failed", "refunded", "cancelled", "fraud_refund")
STARTS = ("success", "delayed", "sent", "created", "started")
MONTHS = {"month": 1, "year": 12}


class _Unknown(Exception):
    """An answer that is not as it was described. What it was is not repeated anywhere."""


# What reading an answer of an unexpected form can raise.
ODD = (_Unknown, ValueError, KeyError, TypeError, AttributeError)
STRANGE = "the provider sent an unknown answer"


class Hostinger:
    name = "hostinger"

    def __init__(self, token: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not token:
            raise ValueError("HOSTINGER_TOKEN is missing")
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            transport=transport,
            timeout=TIMEOUT,
            follow_redirects=False,  # the key must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    # Reading

    async def offers(self) -> list[Offer]:
        return await self._ask("GET", f"{BILLING}/catalog?category=VPS", _offers)

    async def data_centers(self) -> dict[int, str]:
        return dict(await self._ask("GET", f"{VPS}/data-centers", _each(_center)))

    async def templates(self) -> dict[int, str]:
        return dict(await self._ask("GET", f"{VPS}/templates", _each(_template)))

    async def servers(self) -> list[Machine]:
        """All or an error. One that is left out would look as if it had not been bought."""
        return await self._ask("GET", f"{VPS}/virtual-machines", _each(_machine))

    async def server(self, server_id: int) -> Machine:
        return await self._ask("GET", f"{VPS}/virtual-machines/{server_id:d}", _machine)

    async def subscriptions(self) -> list[Subscription]:
        return await self._ask("GET", f"{BILLING}/subscriptions", _each(_subscription))

    # Spending money

    async def buy(self, wanted: Purchase) -> Done:
        body = {"item_id": wanted.item_id, "setup": _setup(wanted)}
        return await self._pay(f"{VPS}/virtual-machines", _bought, body)

    async def renew(self, subscription_id: str) -> Done:
        return await self._pay(f"{BILLING}/subscriptions/{_id(subscription_id)}/renew", _order)

    async def _pay(self, path: str, read: Callable[[Any], Done], body: Any = None) -> Done:
        """Whatever is not clearly a no may have cost money. Then it is Unclear."""
        try:
            answer = await self._client.post(ADDRESS + path, json=body, timeout=LONGEST_ORDER)
        except httpx.HTTPError as problem:
            raise Unclear(type(problem).__name__) from None
        status = answer.status_code
        if status == 429:
            raise ProviderAway("status 429", _wait(answer))
        if status in (401, 422):
            raise ProviderRefused(f"status {status}")
        if status not in (200, 202):
            raise Unclear(f"status {status}")
        try:
            return (read if status == 200 else _on_its_way)(answer.json())
        except ODD:
            raise Unclear(STRANGE) from None

    # Everything else. All of it is safe to repeat.

    async def stop_renewing(self, subscription_id: str) -> None:
        path = f"{BILLING}/subscriptions/{_id(subscription_id)}/auto-renewal/disable"
        if (await self._ask("DELETE", path, _subscription)).renews_itself:
            raise ProviderAway("it would still renew itself")

    async def set_up(self, server_id: int, wanted: Purchase) -> Machine:
        if (await self.server(server_id)).state != "initial":
            raise ProviderRefused("only a new server can be set up")
        path = f"{VPS}/virtual-machines/{server_id:d}/setup"
        return await self._ask("POST", path, _machine, _setup(wanted))

    async def add_script(self, name: str, text: str) -> int:
        if len(text.encode()) > MOST_SCRIPT:
            raise ProviderRefused("the script is too long")
        path = f"{VPS}/post-install-scripts"
        for number, old in await self._named(path, name, _script):
            if old != text:
                raise ProviderRefused("another script has this name")
            return number
        return await self._ask("POST", path, _number, {"name": name, "content": text})

    async def drop_script(self, name: str) -> None:
        path = f"{VPS}/post-install-scripts"
        for number, _ in await self._named(path, name, _script):
            await self._ask("DELETE", f"{path}/{number:d}", lambda _: None, gone_is_fine=True)

    async def close_doors(self, server_id: int, main: str) -> None:
        """Lets only the main server in, and only to the Runner. All servers share one firewall."""
        path = f"{VPS}/firewall"
        rule = {"protocol": "TCP", "port": str(PORT), "source": "custom", "source_detail": main}
        found = await self._named(path, FIREWALL, _firewall)
        if found:
            wall, rules = found[0]
        else:
            wall, rules = await self._ask("POST", path, _number, {"name": FIREWALL}), []
        # A new one drops everything. The rule comes first, because one that is added to a firewall
        # in use counts only after another step.
        if not rules:
            await self._ask("POST", f"{path}/{wall:d}/rules", lambda _: None, rule)
        elif rules != [{**rule, "action": "accept"}]:
            raise ProviderRefused("the firewall has other doors")
        path = f"{path}/{wall:d}/activate/{server_id:d}"
        if await self._ask("POST", path, lambda one: one["state"]) not in STARTS:
            raise ProviderAway("the firewall did not start")

    async def _named[T](self, path: str, name: str, read: Callable[[Any], T]) -> list[T]:
        """Those with this name, on whichever page they are."""

        def page_of(found: Any) -> tuple[list[tuple[str, T]], int]:
            entries = [(_is(one["name"], str), read(one)) for one in _is(found["data"], list)]
            return entries, _whole(found["meta"]["total"])

        named: list[T] = []
        seen = 0
        for page in range(1, MOST_PAGES + 1):
            entries, total = await self._ask("GET", f"{path}?page={page}", page_of)
            named += [one for known, one in entries if known == name]
            seen += len(entries)
            if seen >= total:
                return named
            if not entries:
                break
        raise ProviderAway("the list did not end")

    async def _ask[T](
        self,
        method: str,
        path: str,
        read: Callable[[Any], T],
        body: Any = None,
        *,
        gone_is_fine: bool = False,
    ) -> T:
        try:
            answer = await self._client.request(method, ADDRESS + path, json=body)
        except httpx.HTTPError as problem:
            raise ProviderAway(type(problem).__name__) from None
        status = answer.status_code
        if status == 429:
            raise ProviderAway("status 429", _wait(answer))
        if status == 404 and gone_is_fine:
            return read(None)
        if 400 <= status < 500:
            raise ProviderRefused(f"status {status}")
        if status != 200:
            raise ProviderAway(f"status {status}")
        try:
            return read(answer.json())
        except ODD:
            raise ProviderAway(STRANGE) from None


def _wait(answer: httpx.Response) -> float:
    given = answer.headers.get("retry-after", "")
    return min(float(given), LONGEST_WAIT) if re.fullmatch(r"\d{1,6}", given) else SHORT_WAIT


def _id(text: str) -> str:
    if not ID.fullmatch(text):
        raise ProviderRefused("this is no number of a subscription")
    return text


def _setup(wanted: Purchase) -> dict[str, Any]:
    """Without a password, Hostinger makes one that nobody sees. Nobody has to get in."""
    return {
        "template_id": wanted.template_id,
        "data_center_id": wanted.data_center_id,
        "hostname": wanted.hostname,
        "post_install_script_id": wanted.script_id,
        "enable_backups": False,  # on if nothing is said, and there is nothing to keep
        "install_monarx": False,
    }


# Reading answers. Nothing is converted, because a guess here could cost money.


def _is[T](value: Any, kind: type[T]) -> T:
    if type(value) is not kind:  # True is also an int for isinstance
        raise _Unknown
    return value


def _whole(value: Any) -> int:
    if _is(value, int) < 0:
        raise _Unknown
    return int(value)


def _maybe[T](value: Any, kind: type[T]) -> T | None:
    return None if value is None else _is(value, kind)


def _each[T](read: Callable[[Any], T]) -> Callable[[Any], list[T]]:
    return lambda found: [read(one) for one in _is(found, list)]


def _number(one: Any) -> int:
    return _whole(one["id"])


def _center(one: Any) -> tuple[int, str]:
    number, country = _number(one), _maybe(one["location"], str)
    name = _maybe(one["city"], str) or _maybe(one["name"], str) or f"Place {number}"
    return number, f"{name} ({country})" if country else name


def _template(one: Any) -> tuple[int, str]:
    return _number(one), _is(one["name"], str)


def _script(one: Any) -> tuple[int, str]:
    return _number(one), _is(one["content"], str)


def _firewall(one: Any) -> tuple[int, list[dict[str, Any]]]:
    names = ("action", "protocol", "port", "source", "source_detail")
    return _number(one), [{name: rule[name] for name in names} for rule in _is(one["rules"], list)]


def _offers(found: Any) -> list[Offer]:
    """What cannot be read is not offered, so nobody can buy it."""
    offers = []
    for one in _is(found, list):
        if one["category"] != "VPS":
            continue
        for price in one["prices"]:
            try:
                if price["currency"] == "USD" and price["period_unit"] in MONTHS:
                    offers.append(_offer(one, price))
            except ODD:
                continue
    return offers


def _offer(one: Any, price: Any) -> Offer:
    return Offer(
        item_id=_is(price["id"], str),
        name=_is(one["name"], str),
        price=_whole(price["price"]),
        first_price=_whole(price["first_period_price"]),
        months=_whole(price["period"]) * MONTHS[price["period_unit"]],
        # The description promises nothing about sizes. Not before a real answer has shown them.
        memory_mb=None,
        disk_mb=None,
        cpus=None,
    )


def _machine(one: Any) -> Machine:
    addresses = one["ipv4"] or []
    return Machine(
        id=_number(one),
        subscription_id=_maybe(one["subscription_id"], str),
        data_center_id=_maybe(one["data_center_id"], int),
        hostname=_is(one["hostname"], str),
        state=_is(one["state"], str),
        address=_is(addresses[0]["address"], str) if addresses else None,
        memory_mb=_whole(one["memory"]),
        disk_mb=_whole(one["disk"]),
        cpus=_whole(one["cpus"]),
    )


def _subscription(one: Any) -> Subscription:
    ends = _maybe(one["expires_at"], str)
    end = datetime.fromisoformat(ends) if ends else None
    if end and end.tzinfo is None:
        raise _Unknown
    return Subscription(
        id=_is(one["id"], str),
        status=_is(one["status"], str),
        renews_itself=_is(one["is_auto_renewed"], bool),
        ends=end,
        renewal_price=_whole(one["renewal_price"]),
        currency=_is(one["currency_code"], str),
    )


def _order(one: Any) -> Done:
    if one["status"] in FAILED:
        raise ProviderRefused(f"the order is {one['status']}")
    if one["status"] not in GOES_ON or one["currency"] != "USD":
        raise _Unknown
    return Done("done", _number(one), _maybe(one["subscription_id"], str), _whole(one["total"]))


def _bought(found: Any) -> Done:
    order = _order(found["order"])
    machine = _machine(found["virtual_machine"])
    return Done("done", order.order_id, order.subscription_id, order.total, machine)


def _on_its_way(found: Any) -> Done:
    """202: paid later, and not set up."""
    return Done("paying", _number(found), _maybe(found["subscription_id"], str))
