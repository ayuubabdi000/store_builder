"""The one error format every API response uses (FR-036)."""

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ErrorBody(BaseModel):
    code: str
    message: str
    work_saved: bool = False
    next_action: str
    job_id: str | None = None
    fields: dict[str, str] | None = None
    losses: list[dict[str, Any]] | None = None  # what the owner would lose. Only for them.


class AppError(Exception):
    """An expected failure. Its text is shown to the user, so keep it plain."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        next_action: str,
        *,
        work_saved: bool = False,
        job_id: str | None = None,
        fields: dict[str, str] | None = None,
        losses: Sequence[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.body = ErrorBody(
            code=code,
            message=message,
            next_action=next_action,
            work_saved=work_saved,
            job_id=job_id,
            fields=fields,
            losses=list(losses) if losses else None,
        )


def not_found() -> AppError:
    """Also used for another user's record, so the answer never reveals that it exists."""
    return AppError(404, "not_found", "We could not find that.", "Check the address and try again.")


def _respond(status: int, body: ErrorBody) -> JSONResponse:
    return JSONResponse({"error": body.model_dump(exclude_none=True)}, status_code=status)


def error_response(error: AppError) -> JSONResponse:
    return _respond(error.status, error.body)


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101
    return error_response(exc)


async def _invalid(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    # Only the field and the reason: the submitted value could be a password.
    fields = {
        ".".join(str(part) for part in error["loc"][1:]) or "request": str(error["msg"])
        for error in exc.errors()
    }
    return _respond(
        422,
        ErrorBody(
            code="invalid_input",
            message="Some details need fixing.",
            next_action="Correct the marked fields and try again.",
            fields=fields,
        ),
    )


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101
    if exc.status_code == 404:
        return error_response(not_found())
    return _respond(
        exc.status_code,
        ErrorBody(
            code="request_refused",
            message="That request is not allowed.",
            next_action="Go back and try again.",
        ),
    )


async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unexpected error", exc_info=exc, extra={"path": request.url.path})
    return _respond(
        500,
        ErrorBody(
            code="unexpected",
            message="Something went wrong on our side.",
            next_action="Try again in a moment.",
        ),
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(RequestValidationError, _invalid)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected)
