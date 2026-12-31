"""A brand from what the owner says, by fixed rules and without AI (012, FR-1110)."""

from store_builder.agents.schemas import BrandProfile, Colors, Look, Voice
from store_builder.core.database import Record
from store_builder.own.colors import TEXT, WHITE, mix, readable, surface_of

MODEL = "owner"  # who made it, where another brand names its AI
# To choose from. White words can be read on all of them. The first one counts until then.
COLORS = ["#1f5c4a", "#7a2f45", "#1d4f82", "#8a4b1c", "#3d3a63"]
FONT = "DM Sans"
VOICE = Voice(tone="Friendly and plain", use=[], avoid=[])


def colors_from(color: str) -> Colors:
    primary = readable(color)
    return Colors(
        background=WHITE,
        surface=surface_of(primary),
        text=TEXT,
        primary=primary,
        accent=mix(primary, WHITE, 0.2),
    )


def words_of(name: str, what: str) -> dict[str, str]:
    """Only the owner's own words, so that nothing is claimed that they did not say."""
    return {"tagline": what, "description": f"{name}: {what}"}


def own_brand(name: str, what: str, color: str | None) -> BrandProfile:
    return BrandProfile(
        name=name,
        **words_of(name, what),
        voice=VOICE,
        look=Look(colors=colors_from(color or COLORS[0]), font=FONT, style_words=[]),
        reason="It is made from your own words and your color.",
    )


def changed_brand(
    old: BrandProfile, before: Record, name: str, what: str, color: str | None
) -> BrandProfile:
    """Changes only what the owner has changed here. What they wrote on the brand page stays."""
    ours = words_of(before.get("business_name") or old.name, before.get("description") or "")
    new = words_of(name, what)
    texts = {key: new[key] if getattr(old, key) == ours[key] else getattr(old, key) for key in new}
    look = old.look
    if color and readable(color) != look.colors.primary:
        look = look.model_copy(update={"colors": colors_from(color)})
    return old.model_copy(update={"name": name, **texts, "look": look})
