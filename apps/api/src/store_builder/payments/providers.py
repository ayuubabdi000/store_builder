"""Chooses the payment service from the settings."""

from store_builder.core.config import Settings
from store_builder.core.database import CheckoutData, Database
from store_builder.payments.base import PaymentService
from store_builder.payments.chainpayments import ChainPayments
from store_builder.payments.pretend import PretendPayments


def open_payments(settings: Settings, database: Database) -> PaymentService | None:
    if settings.payment_provider == "off":
        return None
    if settings.payment_provider == "pretend":
        return PretendPayments(
            [CheckoutData(database), CheckoutData(database, "credits")], settings.workspace_origin
        )
    return ChainPayments(settings.chainpayments_api_key.get_secret_value())
