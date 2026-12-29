"""An invented payment service, for development, tests, and the test copy.

It has a page with four buttons. What was pressed is kept with the checkout, because the program
that shows the page and the one that asks are not the same.
"""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Request, Response

from store_builder.core.config import Settings
from store_builder.core.database import CheckoutData, Record
from store_builder.core.errors import not_found
from store_builder.payments.base import Made, Order, PaymentMissing, Seen

PATH = "/api/v1/pretend-payments"
router = APIRouter(prefix="/pretend-payments", tags=["pretend"], include_in_schema=False)
BUTTONS = {
    "paid": "Pay",
    "less": "Pay too little",
    "late": "Pay too late",
    "nothing": "Let the time run out",
}
STATUS = {
    "paid": "confirmed",
    "less": "underpaid",
    "late": "expired_received",
    "nothing": "expired",
}


class PretendPayments:
    name = "pretend"
    is_test = True

    def __init__(self, data: Sequence[CheckoutData], workspace: str) -> None:
        self._data, self._workspace = data, workspace

    async def close(self) -> None:
        pass

    async def create(self, order: Order) -> Made:
        return Made(
            id=f"pretend-{order.reference}",
            url=f"{self._workspace}{PATH}/{order.reference}",
            due=order.amount,
            offset=Decimal(0),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )

    async def read(self, payment_id: str) -> Seen:
        found = [await data.by_payment(payment_id) for data in self._data]
        one = next((one for one in found if one), None)
        if one is None:
            raise PaymentMissing
        pressed = one.get("pretend", "")
        due = Decimal(one["due"])
        received = {"paid": due, "less": due / 2, "late": due}.get(pressed)
        return Seen(
            id=payment_id,
            reference=str(one["_id"]),
            is_test=True,
            status=STATUS.get(pressed, "pending"),
            paid=pressed == "paid",
            chain=one["chain"],
            token=one["token"],
            expected=due,
            received=received,
            tx=f"pretend{one['_id'].hex}" if received else None,
        )


async def _open(request: Request, checkout_id: UUID) -> tuple[CheckoutData, Record]:
    state = request.app.state
    if state.settings.payment_provider == "pretend":
        for checkouts in (state.checkouts, state.credit_checkouts):
            if found := await checkouts.find(checkout_id):
                return checkouts, found
    raise not_found()


@router.get("/{checkout_id}")
async def page(checkout_id: UUID, request: Request) -> Response:
    _, one = await _open(request, checkout_id)
    buttons = "".join(
        f'<p><button name="press" value="{name}">{text}</button></p>'
        for name, text in BUTTONS.items()
    )
    shown = (
        '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
        "<title>Pretended payment</title><h1>Pretended payment</h1>"
        f"<p>{one['due']} {one['token']} on {one['chain']}. No money moves here.</p>"
        f'<form method="post" action="{PATH}/{checkout_id}">{buttons}</form></html>'
    )
    return Response(shown, media_type="text/html")


@router.post("/{checkout_id}")
async def press(checkout_id: UUID, request: Request) -> Response:
    checkouts, one = await _open(request, checkout_id)
    settings: Settings = request.app.state.settings
    pressed = (await request.body())[:40].decode(errors="replace").partition("press=")[2]
    if pressed in BUTTONS:
        await checkouts.pretend(one["_id"], pressed)
    return Response(
        status_code=303,
        headers={"Location": f"{settings.workspace_origin}/account/{checkouts.buys}"},
    )
