"""Chooses the coding model from the settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import CodingModel
from store_builder.models_gateway.remote import RemoteCodingModel
from store_builder.models_gateway.stand_in import StandInModel


@asynccontextmanager
async def open_coding_model(settings: Settings) -> AsyncIterator[CodingModel]:
    if settings.coding_model_provider == "stand_in":
        yield StandInModel()
        return
    model = RemoteCodingModel(
        settings.coding_model_url, settings.coding_model_token.get_secret_value()
    )
    try:
        yield model
    finally:
        await model.close()
