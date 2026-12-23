"""The kinds of job that exist. Each feature adds its own here."""

from store_builder.agents.graph import CREATE_BRAND, CREATE_STORE
from store_builder.jobs.kinds import JobKind

KINDS: dict[str, JobKind] = {"create_store": CREATE_STORE, "create_brand": CREATE_BRAND}
