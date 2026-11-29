"""Error contract (D2): {"error": ..., "details": [{"field", "message"}]}."""

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.routing import Match

from ticket_system.store import TicketNotFoundError

logger = logging.getLogger(__name__)

VALIDATION_FAILED = "Validation failed"

# FastAPI's text for a body its JSON parser fails on other than by syntax: nesting too deep,
# an oversized number, text that is not UTF-8.
UNPARSABLE_BODY = "There was an error parsing the body"

METHODS = ("DELETE", "GET", "HEAD", "PATCH", "POST", "PUT")

# FastAPI prefixes each location with the part of the request it came from.
REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    """Documents the contract in OpenAPI; `details` appears only on validation errors."""

    error: str
    details: list[ErrorDetail] | None = None


def to_details(errors: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    """Convert Pydantic errors to the contract. Rejected input values are never echoed."""
    details = []
    for error in errors:
        if error["type"] == "json_invalid":
            details.append({"field": "body", "message": "Malformed JSON"})
            continue
        loc = list(error["loc"])
        path = loc[1:] if len(loc) > 1 and loc[0] in REQUEST_PARTS else loc
        field = ".".join(str(part) for part in path) or "body"
        details.append({"field": field, "message": error["msg"]})
    return details


async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={"error": VALIDATION_FAILED, "details": to_details(exc.errors())},
    )


def allowed_methods(request: Request) -> str:
    """Starlette names only the methods of the first route that matches the path."""
    return ", ".join(
        method
        for method in METHODS
        if any(
            route.matches({**request.scope, "method": method})[0] is Match.FULL
            for route in request.app.routes
        )
    )


async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    content: dict[str, Any] = {"error": exc.detail}
    headers = dict(exc.headers or {})
    if exc.status_code == 400 and exc.detail == UNPARSABLE_BODY:
        content = {
            "error": VALIDATION_FAILED,
            "details": [{"field": "body", "message": "Malformed JSON"}],
        }
    elif exc.status_code == 405:
        headers["Allow"] = allowed_methods(request)
    return JSONResponse(status_code=exc.status_code, content=content, headers=headers)


async def handle_ticket_not_found(_: Request, __: TicketNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": "Ticket not found"})


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("%s %s failed", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(TicketNotFoundError, handle_ticket_not_found)
    app.add_exception_handler(Exception, handle_unexpected_error)
