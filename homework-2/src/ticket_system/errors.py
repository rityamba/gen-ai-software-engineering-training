"""Error contract (D2): {"error": ..., "details": [{"field", "message"}]}."""

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)

VALIDATION_FAILED = "Validation failed"

# FastAPI prefixes each location with the part of the request it came from.
REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}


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


async def handle_http_error(_: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code, content={"error": exc.detail}, headers=exc.headers
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("%s %s failed", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
