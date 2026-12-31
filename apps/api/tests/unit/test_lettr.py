"""What Lettr gets, and what each of its answers means (013, R1 to R4)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from store_builder.mail.base import Letter, MailPaused, MailRefused, MailUnavailable
from store_builder.mail.lettr import LettrMail
from tests.fakes.lettr import KEY, FakeLettr, says

TO = "amina@example.com"


def mail(lettr: FakeLettr) -> LettrMail:
    return LettrMail(KEY, "Store Builder <hello@store.example>", lettr)


async def test_nothing_is_followed_or_changed() -> None:
    """Without these, Lettr changes every link, and replaces what stands in braces (SC-1209)."""
    lettr, number = FakeLettr(), uuid4()
    name = "{{ admin }} {{{x}}}"
    letter = Letter(TO, name, f"{name}\nhttps://store.example/link#KEY", kind="confirm")
    await mail(lettr).send(Letter(**{**vars(letter), "number": number}))
    await mail(lettr).send(
        Letter(TO, "x", "x", html="<p>x</p>", sender="Hodan", answers_to="h@x.example")
    )
    first, second = lettr.asked
    for one in lettr.asked:
        assert one["options"] == {
            "open_tracking": False,
            "click_tracking": False,
            "perform_substitutions": False,
            "transactional": True,
        }
        assert one["from"] == "hello@store.example" and one["to"] == [TO]
    assert first["subject"] == name and first["text"] == letter.text
    assert first["metadata"] == {"message": str(number)} and lettr.keys[0] == str(number)
    assert first["from_name"] == "Store Builder" and "html" not in first and "reply_to" not in first
    assert second["from_name"] == "Hodan" and second["reply_to"] == "h@x.example" and second["html"]


async def test_the_same_number_reaches_a_person_once() -> None:
    lettr, number = FakeLettr(), uuid4()
    lettr.next = ["lost"]
    with pytest.raises(MailUnavailable) as lost:
        await mail(lettr).send(Letter(TO, "x", "first link", number=number))
    assert lost.value.maybe
    await mail(lettr).send(Letter(TO, "x", "second link", number=number))  # and this is no problem
    assert lettr.boxes[str(number)]["text"] == "first link" and lettr.got[TO] == 1


@pytest.mark.parametrize(
    ("answer", "maybe", "after"),
    [
        ("away", False, None),
        ("lost", True, None),
        (says(500, "send_error"), True, None),
        (says(502, "transmission_failed"), True, None),
        (says(503, "auth_unavailable", Retry_After="30"), False, 30),
        (says(429, "rate_limit_exceeded", Retry_After="2"), False, 2),
        (says(409, "idempotency_in_progress", Retry_After="1"), True, 1),
        (says(404), False, None),
        (says(302, Location="https://elsewhere.example"), False, None),
    ],
)
async def test_again_later(answer: object, maybe: bool, after: int | None) -> None:
    lettr = FakeLettr()
    lettr.next = [answer]  # type: ignore[list-item]
    with pytest.raises(MailUnavailable) as problem:
        await mail(lettr).send(Letter(TO, "x", "x"))
    assert (problem.value.maybe, problem.value.after) == (maybe, after)
    assert TO not in str(problem.value) and KEY not in str(problem.value)
    assert len(lettr.asked) == 1  # it never tries again by itself, or follows elsewhere


@pytest.mark.parametrize(
    ("answer", "address"),
    [
        (says(422, "validation_error", {"to.0": ["not valid"]}), True),
        (says(422, "validation_error", {"subject": ["too long"]}), False),
        (says(422, "validation_error", ["strange"]), False),
        (lambda _: httpx.Response(200, json={"data": {"accepted": 0, "rejected": 1}}), True),
    ],
)
async def test_never(answer: object, address: bool) -> None:
    lettr = FakeLettr()
    lettr.next = [answer]  # type: ignore[list-item]
    with pytest.raises(MailRefused) as problem:
        await mail(lettr).send(Letter(TO, "x", "x"))
    assert problem.value.address == address and TO not in str(problem.value)


async def test_nothing_goes_for_a_while() -> None:
    lettr, now = FakeLettr(), datetime.now(UTC)
    soon = str(int((now + timedelta(hours=3)).timestamp()))
    lettr.next = [
        says(429, "daily_quota_exceeded", X_Daily_Reset=soon),
        says(429, "hourly_quota_exceeded"),
        says(429, "quota_exceeded", X_Monthly_Reset=soon),
        says(400, "unconfigured_domain"),
        says(401),
        says(403, "domain_not_allowed"),
    ]
    hours, wrong = [], []
    for _ in range(6):
        with pytest.raises(MailPaused) as problem:
            await mail(lettr).send(Letter(TO, "x", "x"))
        hours.append(round((problem.value.until - now).total_seconds() / 3600, 1))
        wrong.append(problem.value.wrong)
        assert TO not in str(problem.value)
    # Of a month it is asked again after an hour, because the plan can change.
    assert hours == [3, 1, 1, 0.2, 0.2, 0.2] and wrong == [False] * 3 + [True] * 3


async def test_what_is_left() -> None:
    lettr = FakeLettr()
    assert await mail(lettr).send(Letter(TO, "x", "x")) == []  # a paid plan says nothing
    lettr.headers = {
        "X-Daily-Limit": "100",
        "X-Daily-Remaining": "75",
        "X-Daily-Reset": "1798761600",
    }
    lettr.headers |= {"X-Hourly-Limit": "ten", "X-Hourly-Remaining": "-1"}
    [day] = await mail(lettr).send(Letter(TO, "x", "x"))
    assert (day.span, day.limit, day.left, day.until.year) == ("day", 100, 75, 2027)


@pytest.mark.parametrize("content", [b"", b"[]", b"<html>", b"x" * 100_000])
async def test_a_strange_answer(content: bytes) -> None:
    lettr = FakeLettr()
    lettr.next = [lambda _: httpx.Response(200, content=content)]
    assert await mail(lettr).send(Letter(TO, "x", "x")) == []  # it was taken
