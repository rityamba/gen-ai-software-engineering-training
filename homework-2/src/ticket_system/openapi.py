"""OpenAPI document with the 400 contract instead of FastAPI's 422 (T1.7)."""

from typing import Any

from fastapi import FastAPI

UNUSED_SCHEMAS = ("HTTPValidationError", "ValidationError")


def use_error_contract(app: FastAPI) -> None:
    """Drop the generated 422 responses; routes declare their own 400."""
    generate = app.openapi

    def openapi() -> dict[str, Any]:
        document = generate()
        for path in document["paths"].values():
            for operation in path.values():
                operation["responses"].pop("422", None)
        for name in UNUSED_SCHEMAS:
            document["components"]["schemas"].pop(name, None)
        return document

    app.openapi = openapi  # type: ignore[method-assign]
