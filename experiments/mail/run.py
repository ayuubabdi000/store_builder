"""Five emails with a test key of Lettr (T964 of specs/013-email).

From apps/api: uv run python ../../experiments/mail/run.py show | send

The owner puts LETTR_KEY=lttr_sandbox_… into .env. "show" prints what would be sent, and sends
nothing. "send" needs the owner's yes each time. With a test key, all five go to the mailbox of the
person who made the key, whatever address is written. A real key is refused.
"""

import asyncio
import sys
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from store_builder.core.config import Settings
from store_builder.mail.base import Letter, MailPaused, MailRefused, MailUnavailable
from store_builder.mail.lettr import LettrMail
from store_builder.mail.orders import order_letter
from store_builder.mail.texts import write

TO = "amina@example.com"  # invented. A test key never writes to it.
HOME = "https://store.example"


def order(settings: Settings, language: str) -> Letter:
    found = {
        "name": "Hodan Fashion",
        "public_name": "hodan-fashion",
        "order": {
            "_id": uuid4(),
            "store_id": uuid4(),
            "number": 12,
            "language": language,
            "currency": "USD",
            "total_minor": 4500,
            "customer_email": TO,
            "step": "on_the_way",
            "steps": [{"step": "on_the_way", "at": datetime.now(UTC), "note": "{{ admin }} at 5"}],
            "payment": {"kind": "wallet", "confirmed_at": datetime.now(UTC)},
            "delivery": {"kind": "deliver", "name": "Hodan", "time": "today"},
        },
    }
    return order_letter(settings, found, "on_the_way")


def letters(settings: Settings) -> list[Letter]:
    link = f"{HOME}/link#only-an-example"
    found = [
        (kind, write(kind, language, TO, link, HOME))  # type: ignore[arg-type]
        for kind, language in (("confirm", "en"), ("password", "so"), ("plan_ends", "en"))
    ]
    found += [("order_step", order(settings, language)) for language in ("en", "so")]
    return [replace(letter, kind=kind, number=uuid4()) for kind, letter in found]


async def main(what: str) -> None:
    settings = Settings(mail_provider="lettr", app_env="development")  # type: ignore[call-arg]
    five = letters(settings)
    if what == "show":
        for one in five:
            print(f"--- {one.kind}: {one.subject}\n{one.text}")
        return
    sender = settings.mail_from or "Store Builder <hello@store.example>"
    settings = settings.model_copy(update={"mail_from": sender})
    if problem := settings.mail_problem():
        raise SystemExit(problem)
    mail = LettrMail(settings.lettr_key.get_secret_value(), sender)
    for one in five:
        try:
            await mail.send(one)
            print(f"{one.kind}: taken")
        except (MailPaused, MailRefused, MailUnavailable) as problem:
            print(f"{one.kind}: {type(problem).__name__}, {problem}")
        await asyncio.sleep(mail.gap)
    await mail.send(five[0])  # the same number again must bring no sixth email
    print("The first one was given to Lettr twice. Only five may arrive.")


if __name__ == "__main__":
    if sys.argv[1:] not in (["show"], ["send"]):
        raise SystemExit("use: show | send")
    asyncio.run(main(sys.argv[1]))
