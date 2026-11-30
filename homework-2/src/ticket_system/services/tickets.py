"""Ticket rules: server-owned fields, dates and the resolution time (FR-1 to FR-4)."""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from ticket_system.models import Status, Ticket, TicketCreate, TicketFilters, TicketUpdate
from ticket_system.store import TicketStore

Clock = Callable[[], datetime]

RESOLVED_STATUSES = frozenset({Status.RESOLVED, Status.CLOSED})
TIME_STEP = timedelta(microseconds=1)


def utc_now() -> datetime:
    return datetime.now(UTC)


class TicketService:
    def __init__(self, store: TicketStore, clock: Clock = utc_now) -> None:
        self._store = store
        self._clock = clock

    def create(self, data: TicketCreate) -> Ticket:
        ticket = self._new(data)
        self._store.add(ticket)
        return ticket

    def create_many(self, records: Iterable[TicketCreate]) -> None:
        """Store all tickets at once, or none if one of them fails."""
        self._store.add_many([self._new(data) for data in records])

    def _new(self, data: TicketCreate) -> Ticket:
        now = self._clock()
        return Ticket(
            **data.model_dump(),
            id=uuid4(),
            created_at=now,
            updated_at=now,
            resolved_at=now if data.status in RESOLVED_STATUSES else None,
        )

    def list(self, filters: TicketFilters) -> list[Ticket]:
        wanted = filters.model_dump(exclude_none=True)
        return [
            ticket
            for ticket in self._store.list()
            if all(getattr(ticket, field) == value for field, value in wanted.items())
        ]

    def get(self, ticket_id: UUID) -> Ticket:
        return self._store.get(ticket_id)

    def update(self, ticket_id: UUID, data: TicketUpdate) -> Ticket:
        def change(current: Ticket) -> Ticket:
            # Strictly increasing even if the clock stands still or goes back (FR-3.3).
            updated_at = max(self._clock(), current.updated_at + TIME_STEP)
            return Ticket(
                **data.model_dump(),
                id=current.id,
                created_at=current.created_at,
                updated_at=updated_at,
                resolved_at=self._resolved_at(current, data.status, updated_at),
                classification=current.classification,
            )

        return self._store.update(ticket_id, change)

    def delete(self, ticket_id: UUID) -> None:
        self._store.delete(ticket_id)

    @staticmethod
    def _resolved_at(current: Ticket, status: Status, now: datetime) -> datetime | None:
        if status not in RESOLVED_STATUSES:
            return None
        return current.resolved_at if current.status in RESOLVED_STATUSES else now
