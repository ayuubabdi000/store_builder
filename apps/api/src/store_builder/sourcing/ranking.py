"""The order of search results, and why a product was chosen (011, FR-1002, FR-1003, FR-1005).

Only fixed points, no AI. Of 100, 60 are for how well a result fits the search, and 40 for its
supplier. A fact that is not known gives half of its points, so an unknown supplier is neither good
nor bad. All numbers are explained in specs/011-better-sourcing/research.md, R3.
"""

from collections.abc import Iterable

from store_builder.marketplace.base import Candidate, Facts
from store_builder.marketplace.catalog import convert

FIT, RATING, VERIFIED, YEARS, ANSWERS, READY = 60, 16, 10, 6, 4, 4
STEP = 2  # points of 100 that each place further down costs
PAID_PLACE = 50  # of 100. Whoever pays for a place gets no advantage by it.
USUAL, USUAL_COUNT = 430, 25  # so many people more, who all gave 4.3
WORST, BEST = 350, 500  # stars, in hundredths
ENOUGH_YEARS = 8
LEAST_ANSWERS = 50  # percent


def fit_at(position: int, *, paid: bool = False) -> int:
    """How well the marketplace itself thinks that a result fits, from its place in the answer."""
    return PAID_PLACE if paid else max(0, 100 - STEP * position)


def fair_score(facts: Facts) -> float | None:
    """The stars in hundredths, careful with few reviews: 5.0 from one person says little."""
    if facts.score is None or not facts.count:
        return None
    return (facts.score * facts.count + USUAL * USUAL_COUNT) / (facts.count + USUAL_COUNT)


def supplier_points(facts: Facts) -> float:
    """From 0 to 40."""
    stars = fair_score(facts)
    parts = (
        (RATING, None if stars is None else (stars - WORST) / (BEST - WORST)),
        (VERIFIED, None if facts.verified is None else float(facts.verified)),
        (YEARS, None if facts.years is None else facts.years / ENOUGH_YEARS),
        (
            ANSWERS,
            None
            if facts.response is None
            else (facts.response - LEAST_ANSWERS) / (100 - LEAST_ANSWERS),
        ),
        (READY, None if facts.ready_to_ship is None else float(facts.ready_to_ship)),
    )
    return sum(most * (0.5 if part is None else min(1.0, max(0.0, part))) for most, part in parts)


def points(item: Candidate) -> float:
    return round(FIT * item.fit / 100 + supplier_points(item.facts), 4)


def ranked(results: Iterable[Candidate]) -> list[Candidate]:
    """The best first. The same results always come in the same order."""

    def key(item: Candidate) -> tuple[float, int, str, str]:
        cost = convert(item.price_minor or 0, item.currency, "USD")
        return -points(item), cost or 0, item.marketplace, item.listing_id

    return sorted(results, key=key)


def reason_for(item: Candidate) -> str:
    """One sentence for the owner. Only what the marketplace said, and nothing that is unknown."""
    facts = item.facts
    said = []
    if facts.verified:
        said.append("is verified by the marketplace")
    if facts.years:
        said.append(f"has been there for {facts.years} {'year' if facts.years == 1 else 'years'}")
    if facts.score is not None and facts.count:
        people = "review" if facts.count == 1 else "reviews"
        said.append(f"has {facts.score / 100:.1f} of 5 from {facts.count} {people}")
    if facts.response is not None and facts.response >= 90:
        said.append(f"answers {facts.response}% of all questions")
    if facts.ready_to_ship:
        said.append("can send it at once")
    start = "It fits the search well" if item.fit >= 70 else "It fits the search"
    if not said:
        return f"{start}. The marketplace says nothing about its supplier."
    listed = said[0] if len(said) == 1 else f"{', '.join(said[:-1])}, and {said[-1]}"
    return f"{start}, and its supplier {listed}."
