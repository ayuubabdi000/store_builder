"""Creates the API application."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Request, Response

from store_builder.accounts.closing import router as closing_router
from store_builder.accounts.deleting import router as store_deletion_router
from store_builder.accounts.deleting_now import router as delete_now_router
from store_builder.accounts.plans import router as plan_router
from store_builder.accounts.power import router as power_router
from store_builder.accounts.routes import router as account_router
from store_builder.accounts.safety import router as safety_router
from store_builder.auth.routes import router as auth_router
from store_builder.commerce.brand import router as brand_router
from store_builder.commerce.customers import router as customer_router
from store_builder.commerce.discount_routes import router as discount_router
from store_builder.commerce.order_routes import router as order_router
from store_builder.commerce.overview import router as overview_router
from store_builder.commerce.product_reviews import router as product_review_router
from store_builder.commerce.products import router as product_router
from store_builder.commerce.provisioning import router as store_router
from store_builder.commerce.receipt_routes import router as receipt_router
from store_builder.commerce.selling_routes import router as selling_router
from store_builder.commerce.stock_routes import router as stock_router
from store_builder.commerce.storefront_routes import router as storefront_router
from store_builder.commerce.table_routes import router as table_router
from store_builder.commerce.visitor_routes import router as visitor_router
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import (
    AccessData,
    AccountData,
    CheckoutData,
    CostData,
    CreditData,
    DomainData,
    HelperData,
    HostedData,
    HostingData,
    LeavingData,
    MailChoiceData,
    MailData,
    NewsData,
    OperatorData,
    OrderData,
    PlaceData,
    PlanData,
    PurchaseData,
    RequestData,
    RuleData,
    ServerData,
    SignUpData,
    SilentData,
    TrustData,
    UsageData,
    connect,
    is_ready,
    require_replica_set,
)
from store_builder.core.errors import AppError, error_response, install_error_handlers
from store_builder.core.limits import Counter, limit_visits
from store_builder.core.logging import configure_logging
from store_builder.credits.buying import router as buying_router
from store_builder.credits.public import router as price_router
from store_builder.credits.routes import router as credit_router
from store_builder.deployments.domain_routes import router as domain_router
from store_builder.deployments.domains import RealNames
from store_builder.deployments.routes import router as deployment_router
from store_builder.health.status import owner_router as note_router
from store_builder.health.status import router as status_router
from store_builder.images.routes import public_router as public_image_router
from store_builder.images.routes import router as image_router
from store_builder.jobs.routes import router as job_router
from store_builder.mail.choice_routes import router as mail_choice_router
from store_builder.mail.choice_routes import stop_router as mail_stop_router
from store_builder.mail.news import router as news_router
from store_builder.mail.reports import router as report_router
from store_builder.marketplace.routes import photo_router
from store_builder.marketplace.routes import router as search_router
from store_builder.operator.routes import PREFIX as OPERATOR
from store_builder.operator.routes import gate
from store_builder.operator.routes import router as operator_router
from store_builder.own.drafts import router as draft_router
from store_builder.own.logos import router as logo_router
from store_builder.own.photos import router as own_photo_router
from store_builder.own.routes import router as own_router
from store_builder.payments.pretend import router as pretend_router
from store_builder.payments.providers import open_payments
from store_builder.payments.routes import router as checkout_router
from store_builder.payments.webhook import router as message_router
from store_builder.previews.routes import router as preview_router
from store_builder.sourcing.routes import router as sourcing_router
from store_builder.trust.contact import router as contact_router
from store_builder.trust.reviews import public_router as rules_router
from store_builder.trust.reviews import router as review_router
from store_builder.workspaces.briefs import router as brief_router
from store_builder.workspaces.changes import router as change_router
from store_builder.workspaces.helpers import invitation_router
from store_builder.workspaces.helpers import router as helper_router
from store_builder.workspaces.routes import router as workspace_router
from store_builder.workspaces.steps import router as step_router
from store_builder.workspaces.summary import router as summary_router

logger = logging.getLogger(__name__)
WORKSPACE_API = "/api/v1"
STOREFRONT_API = "/storefront/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if problem := settings.message_problem():
        raise ValueError(problem)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        client = connect(settings.mongodb_uri.get_secret_value())
        try:
            await require_replica_set(client)
            app.state.mongo = client
            app.state.accounts = AccountData(client[settings.mongodb_database])
            app.state.hosted = HostedData(client[settings.mongodb_database])
            app.state.access = AccessData(client[settings.mongodb_database])
            app.state.trust = TrustData(client[settings.mongodb_database])
            app.state.domains = DomainData(client[settings.mongodb_database])
            app.state.names = RealNames()
            app.state.helpers = HelperData(client[settings.mongodb_database])
            app.state.rules = RuleData(client[settings.mongodb_database])
            app.state.usage = UsageData(client[settings.mongodb_database])
            app.state.operator = OperatorData(client[settings.mongodb_database])
            app.state.plans = PlanData(client[settings.mongodb_database])
            app.state.hosting = HostingData(client[settings.mongodb_database])
            app.state.orders = OrderData(client[settings.mongodb_database])
            app.state.servers = ServerData(client[settings.mongodb_database])
            app.state.places = PlaceData(client[settings.mongodb_database])
            app.state.server_requests = RequestData(client[settings.mongodb_database])
            app.state.checkouts = CheckoutData(client[settings.mongodb_database])
            app.state.credits = CreditData(client[settings.mongodb_database])
            app.state.costs = CostData(client[settings.mongodb_database])
            app.state.credit_checkouts = CheckoutData(client[settings.mongodb_database], "credits")
            app.state.purchases = PurchaseData(client[settings.mongodb_database])
            app.state.payments = open_payments(settings, client[settings.mongodb_database])
            app.state.sign_up = SignUpData(client[settings.mongodb_database])
            app.state.leaving = LeavingData(client[settings.mongodb_database])
            app.state.mail = MailData(client[settings.mongodb_database])
            app.state.mail_choices = MailChoiceData(client[settings.mongodb_database])
            app.state.news = NewsData(client[settings.mongodb_database])
            app.state.silent = SilentData(client[settings.mongodb_database])
            logger.info("api started", extra={"environment": settings.app_env})
            yield
            if app.state.payments:
                await app.state.payments.close()
        finally:
            await client.close()

    public_docs = settings.app_env != "production"
    app = FastAPI(
        title="Store Builder API",
        version="0.1.0",
        lifespan=lifespan,
        openapi_url="/openapi.json" if public_docs else None,
    )
    app.state.settings = settings
    app.state.visits = Counter()
    install_error_handlers(app)

    @app.middleware("http")
    async def protect_workspace_api(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if not request.url.path.startswith(WORKSPACE_API):
            return await call_next(request)
        overview = request.url.path.startswith(WORKSPACE_API + OPERATOR)
        # Browsers always name the page that sent a change, so other websites are refused here.
        changes = request.method not in ("GET", "HEAD", "OPTIONS")
        if changes and request.headers.get("origin") != settings.workspace_origin:
            return error_response(
                AppError(
                    403,
                    "wrong_origin",
                    "That request did not come from the workspace.",
                    "Open the workspace and try again.",
                )
            )
        response = await (gate(request, call_next) if overview else call_next(request))
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    async def health(request: Request) -> dict[str, str]:
        try:
            ready = await is_ready(request.app.state.mongo)
        except Exception:
            logger.exception("database check failed")
            ready = False
        if not ready:
            raise AppError(
                503, "unavailable", "The service is not ready.", "Try again in a moment."
            )
        return {"status": "ok"}

    workspace_api = APIRouter(prefix=WORKSPACE_API)
    for router in (
        auth_router,
        account_router,
        credit_router,
        buying_router,
        price_router,
        workspace_router,
        step_router,
        brief_router,
        summary_router,
        brand_router,
        product_router,
        search_router,
        photo_router,
        image_router,
        own_photo_router,
        own_router,
        logo_router,
        draft_router,
        store_router,
        preview_router,
        deployment_router,
        contact_router,
        closing_router,
        store_deletion_router,
        delete_now_router,
        mail_choice_router,
        news_router,
        mail_stop_router,
        change_router,
        order_router,
        overview_router,
        stock_router,
        selling_router,
        customer_router,
        job_router,
        note_router,
        operator_router,
        review_router,
        discount_router,
        table_router,
        sourcing_router,  # after it, or "table" would be taken for the ID of a product
        receipt_router,
        visitor_router,
        helper_router,
        domain_router,
        product_review_router,
        plan_router,
        power_router,
        checkout_router,
    ):
        workspace_api.include_router(router)
    app.include_router(workspace_api)
    if settings.payment_provider == "pretend":
        app.include_router(pretend_router, prefix=WORKSPACE_API)
    app.include_router(report_router)  # about emails, from the email service
    app.include_router(message_router)  # outside, because it comes from no page of ours
    app.include_router(safety_router, prefix="/api/v1")
    app.include_router(invitation_router, prefix="/api/v1")
    app.include_router(status_router)
    app.include_router(rules_router, prefix="/api/v1")
    for public in (storefront_router, public_image_router):
        app.include_router(public, prefix=STOREFRONT_API, dependencies=[Depends(limit_visits)])
    return app
