"""Which tools each agent may use. Anything else is refused and recorded (FR-010)."""

from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from store_builder.agents.schemas import Agent
from store_builder.core.events import record_event
from store_builder.jobs.queue import ClaimedJob

PERMITTED: dict[Agent, frozenset[str]] = {
    "supervisor": frozenset({"read_job_state", "delegate", "request_revision", "ask_owner"}),
    "business": frozenset({"read_brief"}),
    "brand": frozenset({"read_business_spec", "check_contrast"}),
    "product": frozenset(
        {
            "read_business_spec",
            "read_brand",
            "search_products_by_text",
            "search_products_by_image",
            "get_product_details",
            "suggest_price",
            "propose_catalog",
        }
    ),
    "store_builder": frozenset(
        {"read_business_spec", "read_brand", "read_catalog", "read_config_options"}
    ),
    "design": frozenset({"read_brand", "read_config", "list_files", "read_file"}),
    "code": frozenset({"list_files", "read_file", "write_file", "run_checks"}),
}

Tool = Callable[..., Awaitable[Any]]


class ToolDenied(Exception):
    """An agent tried to use a tool that it does not have."""


class Toolbox:
    """The tools of one agent, working on one job's store."""

    def __init__(self, agent: Agent, job: ClaimedJob, tools: Mapping[str, Tool]) -> None:
        self._agent = agent
        self._job = job
        self._tools = tools

    async def use(self, name: str, **arguments: Any) -> Any:
        if name not in PERMITTED[self._agent] or name not in self._tools:
            denied = self._job.event("tool.denied", agent=self._agent, tool=name[:80])
            await record_event(self._job.store, denied)
            raise ToolDenied(name[:80])
        return await self._tools[name](**arguments)
