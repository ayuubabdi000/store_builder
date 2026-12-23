"""A real worker process with stand-in jobs, so tests can stop it at a bad moment.

Run from apps/api: python -m tests.worker_process <database> <crash|finish>
"""

import asyncio
import os
import sys
from datetime import timedelta

from store_builder.core.database import JobQueueData, StoreData, connect
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob
from store_builder.jobs.worker import Worker

LEASE = timedelta(seconds=1.5)


async def ready(_: StoreData) -> None: ...


async def main(database: str, mode: str) -> None:
    async def run(job: ClaimedJob) -> None:
        async with job.step("first"):
            # Safe to repeat: the result is the same however many times this runs.
            await job.store.update_one("briefs", {}, {"$set": {"category": "from the job"}})
        async with job.step("second"):
            if mode == "crash":
                os._exit(42)

    client = connect(os.environ["WORKER_TEST_URI"])
    queue = JobQueueData(client[database])
    worker = Worker(queue, {"sample": JobKind(run=run, check=ready)}, lease=LEASE)
    async with asyncio.timeout(20):
        while not await worker.run_next():  # noqa: ASYNC110
            await asyncio.sleep(0.1)
    await client.close()


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
