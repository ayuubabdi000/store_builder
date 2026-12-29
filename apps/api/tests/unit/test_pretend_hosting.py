"""The hosting provider that does not exist, and the mistakes that it makes when asked (010)."""

import inspect
from dataclasses import replace
from typing import get_type_hints

import pytest

from store_builder.hosting.base import (
    HostingProvider,
    ProviderAway,
    ProviderRefused,
    Purchase,
    Unclear,
)
from store_builder.hosting.hostinger import Hostinger
from store_builder.hosting.pretend import MONTH, NAMES, Pretend

MAIN = "203.0.113.7"


async def ready() -> tuple[Pretend, Purchase]:
    one = Pretend()
    script = await one.add_script("sb-1", "#!/bin/bash")
    return one, Purchase(MONTH, 1130, 19, "sb-1", script)


async def test_the_whole_way() -> None:
    one, wanted = await ready()
    done = await one.buy(wanted)
    assert (done.state, done.total) == ("done", 1_088) and done.machine and done.subscription_id
    assert done.machine.state == "creating"
    await one.servers()
    machine = await one.server(done.machine.id)
    assert (machine.state, machine.hostname, machine.memory_mb) == ("running", "sb-1", 8_192)
    await one.close_doors(machine.id, MAIN)
    await one.stop_renewing(done.subscription_id)
    await one.drop_script(wanted.script_id)
    await one.drop_script(wanted.script_id)
    [before] = await one.subscriptions()
    assert not before.renews_itself and one.closed == {machine.id: MAIN} and not one.scripts
    assert (await one.renew(done.subscription_id)).total == 2_177  # the later price is higher
    [after] = await one.subscriptions()
    assert before.ends and after.ends and after.ends > before.ends
    assert one.charged == [1_088, 2_177]


async def test_no_answer_after_buying_and_before() -> None:
    """From outside both look the same. Only looking tells them apart."""
    for mistake, bought in (("answer_lost", 1), ("never_arrived", 0)):
        one, wanted = await ready()
        one.mistakes["buy"] = [mistake]  # type: ignore[list-item]
        with pytest.raises(Unclear):
            await one.buy(wanted)
        assert len(await one.servers()) == len(one.charged) == bought
        assert [machine.hostname for machine in await one.servers()] == ["sb-1"] * bought


async def test_a_payment_on_its_way() -> None:
    one, wanted = await ready()
    one.mistakes["buy"] = ["paying"]
    done = await one.buy(wanted)
    assert (done.state, done.machine) == ("paying", None)
    assert await one.servers() == [] and await one.subscriptions() == []
    one.paid()
    [machine] = await one.servers()
    assert (machine.state, machine.subscription_id) == ("initial", done.subscription_id)
    assert machine.hostname != "sb-1"  # it is not set up, and so it can only be found by the other
    assert (await one.set_up(machine.id, wanted)).hostname == "sb-1"
    await one.servers()
    with pytest.raises(ProviderRefused):
        await one.set_up(machine.id, wanted)
    one.paid()
    assert len(one.charged) == 1


async def test_nothing_is_done_after_a_no_or_when_busy() -> None:
    one, wanted = await ready()
    one.mistakes["buy"] = ["refused", "busy"]
    with pytest.raises(ProviderRefused):
        await one.buy(wanted)
    with pytest.raises(ProviderAway) as away:
        await one.buy(wanted)
    assert away.value.after == 60 and not one.charged and await one.servers() == []
    assert (await one.buy(wanted)).state == "done"  # each mistake happens once


@pytest.mark.parametrize("mistake", ["answer_lost", "never_arrived", "paying"])
async def test_a_renewal_can_fail_too(mistake: str) -> None:
    one, wanted = await ready()
    subscription = (await one.buy(wanted)).subscription_id or ""
    [before] = await one.subscriptions()
    one.mistakes["renew"] = [mistake]  # type: ignore[list-item]
    if mistake == "paying":
        assert (await one.renew(subscription)).state == "paying"
    else:
        with pytest.raises(Unclear):
            await one.renew(subscription)
    [after] = await one.subscriptions()
    assert (after.ends != before.ends) == (mistake == "answer_lost")
    one.paid()
    [after] = await one.subscriptions()
    assert (after.ends != before.ends) == (mistake != "never_arrived")


@pytest.mark.parametrize(
    "what", ["offers", "data_centers", "templates", "servers", "subscriptions"]
)
async def test_where_no_money_is_spent_it_is_only_away(what: str) -> None:
    one, _ = await ready()
    one.mistakes[what] = ["never_arrived"]
    with pytest.raises(ProviderAway):
        await getattr(one, what)()
    await getattr(one, what)()


async def test_a_person_chooses_the_mistake_by_its_offer() -> None:
    one, wanted = await ready()
    offers = {offer.item_id: offer for offer in await one.offers()}
    assert set(offers) == set(NAMES) and all("Pretended" in o.name for o in offers.values())
    with pytest.raises(ProviderRefused):
        await one.buy(replace(wanted, item_id="pretend-refused-1m"))
    for item in ("pretend-lost-1m", "pretend-nothing-1m"):
        with pytest.raises(Unclear):
            await one.buy(replace(wanted, item_id=item))
    assert (await one.buy(replace(wanted, item_id="pretend-slow-1m"))).state == "paying"
    one.paid()
    assert len(one.charged) == 1  # only the one whose answer was lost


async def test_what_is_not_there() -> None:
    one, wanted = await ready()
    for wrong in (replace(wanted, item_id="real-kvm2"), replace(wanted, script_id=99)):
        with pytest.raises(ProviderRefused):
            await one.buy(wrong)
    for ask in (one.server(99), one.renew("x"), one.stop_renewing("x"), one.close_doors(9, MAIN)):
        with pytest.raises(ProviderRefused):
            await ask
    with pytest.raises(ProviderRefused):
        await one.add_script("sb-1", "another text")


def test_both_can_be_asked_the_same() -> None:
    """Otherwise a test with the pretended one would say nothing about the real one."""
    asked = [name for name, _ in inspect.getmembers(HostingProvider, inspect.isfunction)]
    asked = [name for name in asked if name[0] != "_"]
    assert len(asked) == 14
    for name in asked:
        wanted = get_type_hints(getattr(HostingProvider, name))
        for kind in (Hostinger, Pretend):
            assert get_type_hints(getattr(kind, name)) == wanted, (kind, name)


def test_it_reaches_nobody() -> None:
    from store_builder.hosting import pretend

    source = inspect.getsource(pretend)
    assert not [word for word in ("httpx", "http://", "https://", "socket") if word in source]
