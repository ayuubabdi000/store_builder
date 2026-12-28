"""Nobody gets a plan with a false message (007, User Story 2)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.fakes.chainpayments import KEY, SECRET, sign
from tests.integration.test_operator import boss, inside, owner, secret
from tests.paying import HOOK, Paying, paying


def nothing_happened(paying: Paying) -> None:
    assert paying.work() == 0
    assert paying.seen()["state"] == "none"
    assert paying.records("plan_payments") == [] == paying.records("payment_events")


def test_without_a_right_signature(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    body = paying.service.message(payment_id)
    right = sign(body)["X-Signature"]
    wrong = (
        {},
        {"X-Signature": ""},
        {"X-Signature": "0" * 64},
        {"X-Signature": right[:-1]},
        {"X-Signature": right + "0"},
        {"X-Signature": f"sha256={right}"},
        {"X-Signature": hashlib.sha256(body).hexdigest()},
        sign(body, "another secret"),
        sign(body, ""),
        {"X-Webhook-Id": "x"},
    )
    for headers in wrong:
        assert paying.say(body, headers) == 401, headers
    # One changed letter, or the same meaning in other bytes.
    assert paying.say(body.replace(b"9.99", b"9.98"), sign(body)) == 401
    assert paying.say(json.dumps(json.loads(body), indent=1).encode(), sign(body)) == 401
    nothing_happened(paying)


def test_a_signed_message_is_not_a_payment(paying: Paying) -> None:
    """Also somebody who knows the secret gets nothing, because the service is asked."""
    payment_id = paying.open()
    body = json.loads(paying.service.message(payment_id))
    body["event"], body["eventId"] = "payment.confirmed", f"{payment_id}:confirmed:9.99"
    body["payment"] |= {"status": "confirmed", "paid": True, "receivedAmount": 9.99}
    assert paying.say(json.dumps(body).encode()) == 200
    assert paying.work() == 1
    assert paying.seen()["state"] == "none" and paying.records("plan_payments") == []


def test_what_is_only_acknowledged(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    test = {"event": "webhook.test", "eventId": "x", "payment": None, "timestamp": "now"}
    for body in (
        json.dumps(test).encode(),
        json.dumps({"event": "invoice.paid"}).encode(),
        paying.service.message(payment_id, payment={"id": "cm-of-another-site"}),
    ):
        assert paying.say(body) == 200
    nothing_happened(paying)


@pytest.mark.parametrize(
    "body",
    [b"", b"[]", b"not json", b"\xff\xfe", b"null", b'{"event": 5}', b'{"payment": {}}',
     b'{"event": "payment.confirmed"}', b'{"event": "payment.confirmed", "eventId": {"$ne": 1}}',
     b'{"event": "payment.x", "eventId": "a", "payment": {"id": {"$ne": null}}}',
     b'{"event": "payment.x", "eventId": "a", "payment": "cm1"}'],
)  # fmt: skip
def test_strange_ones(paying: Paying, body: bytes) -> None:
    paying.open()
    assert paying.say(body) == 400
    nothing_happened(paying)


def test_too_large(paying: Paying) -> None:
    body = b"{" + b" " * 70_000 + b"}"
    assert paying.say(body) == 413


def test_the_same_one_many_times(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    body = paying.service.message(payment_id)
    with ThreadPoolExecutor(8) as people:
        assert set(people.map(lambda _: paying.say(body), range(20))) == {200}
    paying.work()
    until = paying.seen()["paid_until"]
    for _ in range(5):
        assert paying.say(body) == 200
    assert paying.work() == 0
    assert paying.seen()["paid_until"] == until
    assert len(paying.records("plan_payments")) == len(paying.records("payment_events")) == 1


def test_in_a_mixed_up_order(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirming")
    early = paying.service.message(payment_id)
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    paying.work()
    assert paying.say(early) == 200
    assert paying.work() == 0 and paying.seen()["state"] == "runs"
    assert paying.checkout()["state"] == "paid"


def test_it_answers_at_once(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    asked = len(paying.service.asked)
    begun = time.monotonic()
    paying.tell(payment_id)
    assert time.monotonic() - begun < 2
    assert len(paying.service.asked) == asked  # the slow part is not done here


def test_secrets_are_nowhere(paying: Paying, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    payment_id = paying.open()
    paying.say(b"{}", {"X-Signature": SECRET})
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    paying.work()
    shown = json.dumps(paying.seen()) + caplog.text
    assert KEY not in shown and SECRET not in shown
    everything = repr(paying.records("checkouts") + paying.records("payment_events"))
    assert KEY not in everything and SECRET not in everything
    # Only messages come here. A browser finds nothing.
    assert paying.client.get(HOOK).status_code == 405
