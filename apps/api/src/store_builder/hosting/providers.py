"""Chooses the hosting provider from the settings. Only the worker may ask for it (NFR-901)."""

import logging

from store_builder.core.config import Settings
from store_builder.hosting.base import HostingProvider
from store_builder.hosting.hostinger import Hostinger
from store_builder.hosting.pretend import Pretend

logger = logging.getLogger(__name__)


def open_provider(settings: Settings) -> HostingProvider | None:
    """None if it is off. Also if a setting is missing, because the rest of the worker goes on."""
    if settings.hosting_provider == "off":
        return None
    if settings.hosting_provider == "pretend":
        return Pretend()
    if problem := settings.hosting_problem():
        logger.error(f"no server can be bought or renewed. {problem}")
        return None
    return Hostinger(settings.hostinger_token.get_secret_value())
