"""Error contract (D2): {"error": ..., "details": [{"field", "message"}]}."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.routing import Match

from ticket_system.details import ErrorDetail, to_details
from ticket_system.parsers.base import ParseError
from ticket_system.services.importer import UnsupportedFormatError
from ticket_system.store import TicketNotFoundError

logger = logging.getLogger(__name__)

VALIDATION_FAILED = "Validation failed"
UNSUPPORTED_FORMAT = "Unsupported format: use a .csv, .json or .xml file"

# FastAPI's text for a body its JSON parser fails on other than by syntax: nesting too deep,
# an oversized number, text that is not UTF-8.
UNPARSABLE_BODY = "There was an error parsing the body"

METHODS = ("DELETE", "GET", "HEAD", "PATCH", "POST", "PUT")


class ErrorBody(BaseModel):
    """Documents the contract in OpenAPI; `details` appears only on validation errors."""

    error: str
    details: list[ErrorDetail] | None = None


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


async def handle_parse_error(_: Request, exc: ParseError) -> JSONResponse:
    details = [{"field": "file", "message": message} for message in exc.messages]
    return JSONResponse(status_code=400, content={"error": VALIDATION_FAILED, "details": details})


async def handle_unsupported_format(_: Request, __: UnsupportedFormatError) -> JSONResponse:
    return JSONResponse(status_code=415, content={"error": UNSUPPORTED_FORMAT})


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("%s %s failed", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(TicketNotFoundError, handle_ticket_not_found)
    app.add_exception_handler(ParseError, handle_parse_error)
    app.add_exception_handler(UnsupportedFormatError, handle_unsupported_format)
    app.add_exception_handler(Exception, handle_unexpected_error)
