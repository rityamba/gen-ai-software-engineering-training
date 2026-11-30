"""Error details of the contract (§5.3), shared by the error handlers and the import."""

from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import BaseModel

# FastAPI prefixes each location with the part of the request it came from.
REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}


class ErrorDetail(BaseModel):
    field: str
    message: str


def to_details(errors: Iterable[Mapping[str, Any]], whole: str = "body") -> list[dict[str, str]]:
    """Convert Pydantic errors to the contract. Rejected input values are never echoed.

    `whole` is the field of a problem that has no location.
    """
    details = []
    for error in errors:
        if error["type"] == "json_invalid":
            details.append({"field": "body", "message": "Malformed JSON"})
            continue
        loc = list(error["loc"])
        path = loc[1:] if len(loc) > 1 and loc[0] in REQUEST_PARTS else loc
        field = ".".join(str(part) for part in path) or whole
        details.append({"field": field, "message": error["msg"]})
    return details
