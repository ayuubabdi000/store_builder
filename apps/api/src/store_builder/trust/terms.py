"""Agreeing to the terms (FR-322). They are in force only once the operator has approved them."""

from store_builder.core.config import Settings
from store_builder.core.errors import AppError


def terms_needed() -> AppError:
    return AppError(
        409,
        "terms_needed",
        "Read and agree to our terms first.",
        "Then you can go on where you were.",
        work_saved=True,
    )


def check(settings: Settings, version: str | None, adult: bool) -> str | None:
    """The version that somebody agrees to. None while there are no terms in force."""
    if not settings.terms_version:
        return None
    if version != settings.terms_version or not adult:
        raise terms_needed()
    return version
