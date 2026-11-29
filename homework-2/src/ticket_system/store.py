"""In-memory storage (AD-3). Tickets are frozen, so readers never see a half-changed one."""

from collections.abc import Callable, Iterable
from threading import RLock
from uuid import UUID

from ticket_system.models import Ticket


class TicketNotFoundError(Exception):
    """No ticket has the requested id."""


class TicketStore:
    def __init__(self) -> None:
        self._tickets: dict[UUID, Ticket] = {}
        self._lock = RLock()

    def add(self, ticket: Ticket) -> None:
        self.add_many([ticket])

    def add_many(self, tickets: Iterable[Ticket]) -> None:
        """Store all tickets at once: a reader sees either none or all of them."""
        new = {ticket.id: ticket for ticket in tickets}
        with self._lock:
            self._tickets.update(new)

    def get(self, ticket_id: UUID) -> Ticket:
        with self._lock:
            try:
                return self._tickets[ticket_id]
            except KeyError:
                raise TicketNotFoundError from None

    def list(self) -> list[Ticket]:
        """Newest created first; of equal times, the last added first."""
        with self._lock:
            tickets = list(self._tickets.values())
        # reverse=True keeps the sort stable, so the reversed insertion order survives.
        return sorted(reversed(tickets), key=lambda ticket: ticket.created_at, reverse=True)

    def update(self, ticket_id: UUID, change: Callable[[Ticket], Ticket]) -> Ticket:
        """Replace a ticket. `change` runs under the lock, so no other write can come between."""
        with self._lock:
            updated = change(self.get(ticket_id))
            self._tickets[ticket_id] = updated
            return updated

    def delete(self, ticket_id: UUID) -> None:
        with self._lock:
            self.get(ticket_id)
            del self._tickets[ticket_id]
