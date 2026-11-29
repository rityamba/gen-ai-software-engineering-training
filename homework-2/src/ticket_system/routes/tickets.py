"""Ticket endpoints (FR-1 to FR-4)."""

from collections import Counter
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from ticket_system.errors import ErrorBody
from ticket_system.models import Ticket, TicketCreate, TicketFilters, TicketUpdate
from ticket_system.services.tickets import TicketService
from ticket_system.store import TicketNotFoundError

router = APIRouter(prefix="/tickets", tags=["tickets"])

INVALID = {400: {"model": ErrorBody, "description": "Validation failed"}}
NOT_FOUND = {404: {"model": ErrorBody, "description": "Ticket not found"}}


async def get_service(request: Request) -> TicketService:
    return request.app.state.tickets


def parse_id(ticket_id: str) -> UUID:
    """The id is taken as text, so a malformed one is 404 and not a validation error (D14)."""
    try:
        parsed = UUID(ticket_id)
    except ValueError:
        raise TicketNotFoundError from None
    # UUID() also accepts braces, a URN prefix and missing hyphens.
    if str(parsed) != ticket_id.lower():
        raise TicketNotFoundError
    return parsed


async def reject_repeated_filters(request: Request) -> None:
    """FastAPI keeps the last of several values; report repeats with all other problems (D14)."""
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
        TicketFilters.model_validate(dict(params))
    except ValidationError as exc:
        errors += [{**error, "loc": ("query", *error["loc"])} for error in exc.errors()]
    raise RequestValidationError(errors)


Service = Annotated[TicketService, Depends(get_service)]


@router.post("", status_code=status.HTTP_201_CREATED, responses=INVALID)
def create_ticket(data: TicketCreate, service: Service, response: Response) -> Ticket:
    ticket = service.create(data)
    response.headers["Location"] = f"/tickets/{ticket.id}"
    return ticket


@router.get("", responses=INVALID, dependencies=[Depends(reject_repeated_filters)])
def list_tickets(filters: Annotated[TicketFilters, Query()], service: Service) -> list[Ticket]:
    return service.list(filters)


@router.get("/{ticket_id}", responses=NOT_FOUND)
def get_ticket(ticket_id: str, service: Service) -> Ticket:
    return service.get(parse_id(ticket_id))


@router.put("/{ticket_id}", responses=INVALID | NOT_FOUND)
def update_ticket(ticket_id: str, data: TicketUpdate, service: Service) -> Ticket:
    # FastAPI has validated the body by now, so an invalid body is reported first (D28).
    return service.update(parse_id(ticket_id), data)


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_ticket(ticket_id: str, service: Service) -> None:
    service.delete(parse_id(ticket_id))
