"""A real worker process that dies at a chosen moment of a store creation job.

Run from apps/api: python -m tests.generation_process <database> <moment>
"""

import asyncio
import os
import sys
from datetime import timedelta
from typing import Any

from store_builder.agents import graph
from store_builder.core.database import JobQueueData, connect, open_checkpoints
from store_builder.jobs.queue import ClaimedJob
from store_builder.jobs.services import Services
from store_builder.jobs.worker import Worker
from store_builder.marketplace.fake import FakeSearch
from store_builder.models_gateway.stand_in import StandInModel


def die_after(owner: Any, name: str) -> None:
    original = getattr(owner, name)

    async def then_die(*args: Any, **options: Any) -> None:
        await original(*args, **options)
        os._exit(42)

    setattr(owner, name, then_die)


async def main(database: str, moment: str) -> None:
    if moment == "saved":  # the plan is saved, but the workflow does not know it yet
        die_after(graph, "_save_spec")
    elif moment == "branded":
        die_after(graph, "save_generated")
    elif moment == "stocked":  # the products are saved, but the workflow does not know it yet
        die_after(graph, "suggest_products")
    elif moment == "answered":  # the model has replied, and nothing is saved
        die_after(ClaimedJob, "add_usage")
    elif moment == "noted":  # the workflow is paused, but the job still says "running"
        original = ClaimedJob.wait_for

        async def die(self: ClaimedJob, *args: Any) -> None:
            assert original
            os._exit(42)

        ClaimedJob.wait_for = die  # type: ignore[method-assign, assignment]
    uri = os.environ["WORKER_TEST_URI"]
    client = connect(uri)
    with open_checkpoints(uri, database) as checkpoints:
        services = Services(StandInModel(), checkpoints, FakeSearch())
        queue = JobQueueData(client[database])
        worker = Worker(queue, services=services, lease=timedelta(seconds=1.5))
        async with asyncio.timeout(20):
            while not await worker.run_next():  # noqa: ASYNC110
                await asyncio.sleep(0.1)
    await client.close()


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
