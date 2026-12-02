"""Ticket endpoints (FR-1 to FR-4)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from ticket_system.errors import ErrorBody
from ticket_system.models import (
    CreationOptions,
    Suggestion,
    Ticket,
    TicketCreate,
    TicketFilters,
    TicketUpdate,
)
from ticket_system.routes.query import reject_repeated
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


Service = Annotated[TicketService, Depends(get_service)]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=INVALID,
    dependencies=[Depends(reject_repeated(CreationOptions))],
)
def create_ticket(
    data: TicketCreate,
    options: Annotated[CreationOptions, Query()],
    service: Service,
    response: Response,
) -> Ticket:
    ticket = service.create(data, options.auto_classify)
    response.headers["Location"] = f"/tickets/{ticket.id}"
    return ticket


@router.get("", responses=INVALID, dependencies=[Depends(reject_repeated(TicketFilters))])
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


@router.post("/{ticket_id}/auto-classify", responses=NOT_FOUND)
def classify_ticket(ticket_id: str, service: Service) -> Suggestion:
    return service.classify(parse_id(ticket_id))
