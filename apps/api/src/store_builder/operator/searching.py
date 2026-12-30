"""How many searches and looks at suppliers were paid for, and the limit (011, FR-1019)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.core.config import Settings
from store_builder.core.database import AnswerData

router = APIRouter(tags=["operator"])  # inside of the operator's own, behind its gate


class Used(Strict):
    month: str
    searches: int
    looks: int


class SearchUse(Strict):
    now: Used
    before: Used
    looks_a_month: int


class Most(Strict):
    looks_a_month: Annotated[int, Field(ge=0, le=1_000_000)]  # 0 switches the looks off


def data_of(request: Request) -> AnswerData:
    settings: Settings = request.app.state.settings
    return AnswerData(request.app.state.mongo[settings.mongodb_database])


async def _view(data: AnswerData) -> SearchUse:
    now = datetime.now(UTC)
    month, last = f"{now:%Y-%m}", f"{now.replace(day=1) - timedelta(days=1):%Y-%m}"
    return SearchUse(
        now=Used(month=month, **await data.used(month)),
        before=Used(month=last, **await data.used(last)),
        looks_a_month=await data.most_looks(),
    )


@router.get("/search-use")
async def search_use(request: Request) -> SearchUse:
    return await _view(data_of(request))


@router.put("/search-use")
async def set_search_use(body: Most, request: Request) -> SearchUse:
    """Counts at once, also for this month."""
    await data_of(request).set_most_looks(body.looks_a_month)
    await request.app.state.access.note("looks_changed")
    return await _view(data_of(request))
