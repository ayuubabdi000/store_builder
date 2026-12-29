"""Chooses the coding model from the settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import CodingModel
from store_builder.models_gateway.compatible import CompatibleCodingModel
from store_builder.models_gateway.kaggle import KaggleCodingModel
from store_builder.models_gateway.stand_in import StandInModel


@asynccontextmanager
async def open_coding_model(settings: Settings) -> AsyncIterator[CodingModel]:
    if settings.coding_model_provider == "stand_in":
        yield StandInModel()
        return
    url, token = settings.coding_model_url, settings.coding_model_token.get_secret_value()
    model: KaggleCodingModel | CompatibleCodingModel
    if settings.coding_model_provider == "compatible":
        model = CompatibleCodingModel(
            url,
            token,
            settings.coding_model_name,
            settings.coding_model_per_minute,
            send_format=settings.coding_model_format == "auto",
        )
    else:
        model = KaggleCodingModel(url, token)
    try:
        yield model
    finally:
        await model.close()
