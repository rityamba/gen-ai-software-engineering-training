"""Query parameters are strict: a typo or a repeat must not pass silently (D14, D37)."""

from collections import Counter
from collections.abc import Awaitable, Callable

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError


def reject_repeated(model: type[BaseModel]) -> Callable[[Request], Awaitable[None]]:
    """FastAPI keeps the last of several values; report repeats with all other problems of the
    query, which `model` describes."""

    async def check(request: Request) -> None:
        params = request.query_params
        counts = Counter(key for key, _ in params.multi_items())
        repeated = [key for key, count in counts.items() if count > 1]
        if not repeated:
            return
        errors = [
            {"type": "repeated", "loc": ("query", key), "msg": "Must not be repeated"}
            for key in repeated
        ]
        try:
            model.model_validate(dict(params))
        except ValidationError as exc:
            errors += [{**error, "loc": ("query", *error["loc"])} for error in exc.errors()]
        raise RequestValidationError(errors)

    return check
