"""Bulk import endpoint (FR-6)."""

from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException

from ticket_system.errors import ErrorBody
from ticket_system.limits import MAX_FILE_BYTES, TOO_LARGE
from ticket_system.models import CreationOptions
from ticket_system.routes.query import reject_repeated
from ticket_system.services.importer import ImportService, ImportSummary

router = APIRouter(prefix="/tickets", tags=["import"])

ONE_FILE = "Send one named file, in a multipart part called file, and no other parts"

RESPONSES: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorBody, "description": "The file or the query cannot be read"},
    413: {"model": ErrorBody, "description": "The file is too large"},
    415: {"model": ErrorBody, "description": "The format is not supported"},
}

# The form is read by get_upload, so FastAPI cannot generate this part.
REQUEST_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


async def get_importer(request: Request) -> ImportService:
    return request.app.state.importer


async def get_upload(request: Request) -> AsyncIterator[UploadFile]:
    """FastAPI's own file parameter would accept several files and report broken multipart
    without naming the field (§5.1)."""
    try:
        form = await request.form(max_files=1, max_fields=0)
    except (StarletteHTTPException, ValueError):
        # ValueError: a charset in the content type whose codec cannot decode the part's name.
        raise invalid_upload() from None
    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile) or not upload.filename:
            raise invalid_upload()
        yield upload
    finally:
        await form.close()


def invalid_upload() -> RequestValidationError:
    return RequestValidationError([{"type": "upload", "loc": ("body", "file"), "msg": ONE_FILE}])


@router.post(
    "/import",
    responses=RESPONSES,
    openapi_extra=REQUEST_BODY,
    dependencies=[Depends(reject_repeated(CreationOptions))],
)
def import_tickets(
    upload: Annotated[UploadFile, Depends(get_upload)],
    options: Annotated[CreationOptions, Query()],
    importer: Annotated[ImportService, Depends(get_importer)],
) -> ImportSummary:
    content = upload.file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, TOO_LARGE)
    return importer.run(upload.filename or "", content, options.auto_classify)
