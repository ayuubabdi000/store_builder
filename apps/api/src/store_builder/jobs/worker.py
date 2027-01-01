"""Runs queued jobs. Start from apps/api: uv run python -m store_builder.jobs.worker"""

import asyncio
import logging
import signal
from collections.abc import Mapping
from contextlib import suppress
from datetime import UTC, datetime, timedelta

from store_builder.accounts.deleting import delete_what_is_due, end_what_is_old
from store_builder.accounts.plans import look_after_plans
from store_builder.commerce.ending import end_unpaid_orders
from store_builder.commerce.retention import forget_old_shoppers
from store_builder.core.config import get_settings
from store_builder.core.database import (
    AccessData,
    AnswerData,
    CreditData,
    DatabaseUnavailable,
    DomainData,
    HostedData,
    HostingData,
    JobQueueData,
    LeavingData,
    LookData,
    MailChoiceData,
    OrderData,
    PlaceData,
    PlanData,
    RateData,
    RequestData,
    RetentionData,
    ServerData,
    SignData,
    connect,
    open_checkpoints,
    require_replica_set,
)
from store_builder.core.logging import configure_logging
from store_builder.credits.keeping import keep_credits
from store_builder.credits.start import look_after_start
from store_builder.deployments.domains import RealNames
from store_builder.deployments.domains import keep_looking as keep_looking_at_domains
from store_builder.deployments.providers import open_publisher
from store_builder.deployments.waiting import keep_publishing
from store_builder.health.outside import Outside
from store_builder.health.signs import keep_signs
from store_builder.hosting.adding import Adder, keep_adding
from store_builder.hosting.moving import Mover, keep_moving
from store_builder.hosting.offers import keep_offers
from store_builder.hosting.orders import Buyer, keep_buying, may_buy
from store_builder.hosting.providers import open_provider
from store_builder.hosting.renewing import Renewer, keep_renewing
from store_builder.hosting.room import keep_telling
from store_builder.hosting.watching import Watcher, keep_watching, way_in
from store_builder.jobs.kinds import JobKind, Waiting
from store_builder.jobs.queue import ClaimedJob, ClaimLost, JobFailed, claim_next
from store_builder.jobs.registry import KINDS
from store_builder.jobs.services import Services
from store_builder.mail.owners import begin_weeks
from store_builder.mail.providers import open_mail
from store_builder.mail.sending import send_messages
from store_builder.marketplace.providers import open_marketplace
from store_builder.models_gateway.images import open_image_model
from store_builder.models_gateway.providers import open_coding_model
from store_builder.models_gateway.seeing import open_seeing_model
from store_builder.payments.providers import open_payments
from store_builder.payments.watching import Watch, desks
from store_builder.sandbox.provider import MOST_SHOPS, open_sandboxes
from store_builder.sourcing.looking import Looker, keep_looking
from store_builder.sourcing.rates import keep_rates

logger = logging.getLogger(__name__)


class Worker:
    def __init__(
        self,
        queue: JobQueueData,
        kinds: Mapping[str, JobKind] = KINDS,
        *,
        services: Services | None = None,
        concurrency: int = 2,
        lease: timedelta = timedelta(seconds=30),
        poll_seconds: float = 1.0,
        stop_seconds: float = 8.0,
    ) -> None:
        self._queue = queue
        self._kinds = kinds
        self._services = services
        self._concurrency = concurrency
        self._lease = lease
        self._poll_seconds = poll_seconds
        self._stop_seconds = stop_seconds

    async def run(self, stop: asyncio.Event) -> None:
        """Works until told to stop, then gives back whatever cannot finish quickly."""
        loops = [asyncio.create_task(self._loop(stop)) for _ in range(self._concurrency)]
        await stop.wait()
        _, unfinished = await asyncio.wait(loops, timeout=self._stop_seconds)
        for task in unfinished:
            task.cancel()
        await asyncio.gather(*loops, return_exceptions=True)

    async def _loop(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                worked = await self.run_next()
            except Exception:
                logger.exception("could not look for work")
                worked = False
            if not worked:
                with suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), self._poll_seconds)

    async def run_next(self) -> bool:
        """Runs one job. Returns False if there was nothing to do."""
        job = await claim_next(self._queue, self._lease, self._services)
        if job is None:
            return False
        logger.info("job claimed", extra=job.log_fields)
        try:
            await self._work_on(job)
        except ClaimLost:
            logger.warning("job was cancelled or taken over", extra=job.log_fields)
        except DatabaseUnavailable:
            # Nothing can be saved now. The claim runs out, and the job is then picked up again.
            logger.exception("job left for later", extra=job.log_fields)
            return True
        await job.store.forget_progress(job.id)
        return True

    async def _work_on(self, job: ClaimedJob) -> None:
        kind = self._kinds.get(job.kind)
        if kind is None or kind.version != job.workflow_version:
            await job.fail("workflow_changed")
            logger.warning("job is from another version", extra=job.log_fields)
            return
        work = asyncio.ensure_future(kind.run(job))
        claim = asyncio.create_task(_keep_claim(job))
        try:
            await asyncio.wait({work, claim}, return_when=asyncio.FIRST_COMPLETED)
            if not work.done():
                raise ClaimLost(str(job.id))
            if work.cancelled():
                raise RuntimeError("the job cancelled itself")
            result = work.result()
            if isinstance(result, Waiting):
                await job.wait_for(result.question, result.key, result.questions)
                logger.info("job is waiting for the owner", extra=job.log_fields)
            else:
                await job.succeed()
                logger.info("job succeeded", extra=job.log_fields)
        except asyncio.CancelledError:
            await _stop(work)
            await job.release()
            logger.info("job given back", extra=job.log_fields)
            raise
        except (ClaimLost, DatabaseUnavailable):
            raise
        except JobFailed as failure:
            await job.fail(failure.code)
            logger.warning("job failed", extra={**job.log_fields, "code": failure.code})
        except Exception:
            logger.exception("job stopped by an unexpected error", extra=job.log_fields)
            await job.fail("unexpected")
        finally:
            await _stop(work)
            await _stop(claim)


async def _keep_claim(job: ClaimedJob) -> None:
    """Renews the claim until cancelled. Returning means that the job is no longer held."""
    clock = asyncio.get_running_loop().time
    lease = job.lease.total_seconds()
    renewed = clock()
    while True:
        await asyncio.sleep(lease / 3)
        started = clock()
        try:
            # Stop before the claim ends, so that two workers never have the job at once.
            async with asyncio.timeout_at(renewed + lease * 0.9):
                await job.renew()
            renewed = started
        except (ClaimLost, TimeoutError):
            return
        except Exception:
            logger.exception("could not renew the claim", extra=job.log_fields)
            if clock() >= renewed + lease * 0.6:
                return


async def _stop(task: asyncio.Future[Waiting | None] | asyncio.Task[None]) -> None:
    task.cancel()
    await asyncio.wait({task})
    if not task.cancelled():
        task.exception()  # already handled, or no longer matters


async def main() -> None:
    settings = get_settings()
    configure_logging()
    mail = open_mail(settings)  # says at once what is missing
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):  # the last exists only on Windows
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: loop.call_soon_threadsafe(stop.set))
    client = connect(settings.mongodb_uri.get_secret_value())
    try:
        await require_replica_set(client)
        queue = JobQueueData(client[settings.mongodb_database])
        hosted = HostedData(client[settings.mongodb_database])
        uri, name = settings.mongodb_uri.get_secret_value(), settings.mongodb_database
        with open_checkpoints(uri, name) as checkpoints:
            async with (
                open_coding_model(settings) as model,
                open_marketplace(settings) as search,
                open_image_model(settings) as images,
                open_seeing_model(settings) as seeing,
                open_publisher(settings, hosted) as publisher,
            ):
                outside = Outside()
                services = Services(
                    outside.watch("text", model),
                    checkpoints,
                    outside.watch("search", search),
                    settings.job_usage_limit,
                    public_api_url=settings.public_api_url,
                    answers=AnswerData(client[settings.mongodb_database]),
                    images=outside.watch("pictures", images) if images else None,
                    seeing=seeing,
                    sandboxes=open_sandboxes(settings),
                    publisher=publisher,
                    design_usage_limit=settings.design_usage_limit,
                    model_turn=asyncio.Semaphore(settings.coding_model_at_once),
                )
                started = {
                    "kinds": sorted(KINDS),
                    "model": model.name,
                    "search": search.name,
                    "images": images.name if images else "off",
                    "publisher": publisher.name if publisher else "off",
                    "mail": mail.name if mail else "off",
                }
                logger.info("worker started", extra=started)
                worker = Worker(queue, services=services, concurrency=settings.worker_concurrency)
                database = client[settings.mongodb_database]
                unpaid = end_unpaid_orders(RetentionData(database), mail=mail is not None)
                beside = [
                    asyncio.create_task(unpaid),
                    asyncio.create_task(forget_old_shoppers(RetentionData(database))),
                    asyncio.create_task(delete_what_is_due(LeavingData(database))),
                    asyncio.create_task(end_what_is_old(LeavingData(database))),
                    asyncio.create_task(look_after_plans(PlanData(database), settings)),
                    asyncio.create_task(look_after_start(CreditData(database), settings)),
                    asyncio.create_task(keep_credits(CreditData(database), SignData(database))),
                    asyncio.create_task(keep_signs(SignData(database), "worker", outside.trouble)),
                ]
                looks = LookData(database)
                looker = Looker(
                    looks,
                    AnswerData(database),
                    services.marketplace,
                    settings.operator_account.strip().lower(),
                )
                prices = keep_looking(looker, looks, mail=mail is not None)
                beside.append(asyncio.create_task(prices))
                if settings.marketplace_provider != "fake":  # invented prices need no real rates
                    beside.append(asyncio.create_task(keep_rates(RateData(database))))
                if settings.own_addresses == "on":
                    looking = keep_looking_at_domains(DomainData(database), settings, RealNames())
                    beside.append(asyncio.create_task(looking))
                if settings.deployment_provider == "server":
                    watcher = Watcher(
                        ServerData(database),
                        PlaceData(database),
                        way_in(settings),
                        most=MOST_SHOPS,
                        since=datetime.now(UTC),
                    )
                    beside.append(asyncio.create_task(keep_watching(watcher)))
                    mover = Mover(
                        ServerData(database),
                        PlaceData(database),
                        AccessData(database),
                        RequestData(database),
                        most=MOST_SHOPS,
                        operator=settings.operator_account.strip().lower() if mail else "",
                    )
                    beside.append(asyncio.create_task(keep_moving(mover)))
                    telling = keep_telling(PlaceData(database), mail is not None)
                    beside.append(asyncio.create_task(telling))
                    waiting = keep_publishing(PlaceData(database), settings)
                    beside.append(asyncio.create_task(waiting))
                    adder = Adder(ServerData(database), way_in(settings))
                    beside.append(asyncio.create_task(keep_adding(adder)))
                payments = open_payments(settings, database)
                if payments:
                    watch = Watch(
                        payments,
                        desks(database),
                        AccessData(database),
                        SignData(database),
                        settings,
                    )
                    beside.append(asyncio.create_task(watch.run()))
                provider = open_provider(settings)
                if provider:
                    saving = keep_offers(provider, HostingData(database), outside)
                    beside.append(asyncio.create_task(saving))
                if provider and may_buy(provider):
                    buyer = Buyer(
                        OrderData(database),
                        ServerData(database),
                        PlaceData(database),
                        HostingData(database),
                        provider,
                        settings,
                    )
                    beside.append(asyncio.create_task(keep_buying(buyer)))
                    renewer = Renewer(
                        OrderData(database),
                        ServerData(database),
                        PlaceData(database),
                        HostingData(database),
                        SignData(database),
                        provider,
                    )
                    beside.append(asyncio.create_task(keep_renewing(renewer)))
                if mail:
                    access = AccessData(database)
                    beside.append(asyncio.create_task(begin_weeks(MailChoiceData(database))))
                    sender = outside.watch("mail", mail)
                    beside.append(asyncio.create_task(send_messages(access, sender, settings)))
                try:
                    await worker.run(stop)
                finally:
                    for task in beside:
                        await _stop(task)
                    if payments:
                        await payments.close()
                    if provider:
                        await provider.close()
        logger.info("worker stopped")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
