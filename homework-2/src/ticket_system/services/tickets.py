"""Ticket rules: server-owned fields, dates and the resolution time (FR-1 to FR-4)."""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from ticket_system.models import (
    Classification,
    ClassificationSource,
    Status,
    Suggestion,
    Ticket,
    TicketCreate,
    TicketFilters,
    TicketUpdate,
)
from ticket_system.services.classifier import classify
from ticket_system.services.decisions import log_decision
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

    def create(self, data: TicketCreate, auto_classify: bool = False) -> Ticket:
        ticket = self._new(data, auto_classify)
        self._store.add(ticket)
        log_decision(ticket)
        return ticket

    def create_many(self, records: Iterable[TicketCreate], auto_classify: bool = False) -> None:
        """Store all tickets at once, or none if one of them fails."""
        tickets = [self._new(data, auto_classify) for data in records]
        self._store.add_many(tickets)
        for ticket in tickets:
            log_decision(ticket)

    def _new(self, data: TicketCreate, auto_classify: bool) -> Ticket:
        now = self._clock()
        values = data.model_dump()
        classification = None
        if auto_classify:
            suggestion = classify(data.subject, data.description)
            classification = classified(suggestion, now)
            # The client's own values survive, even if they equal the defaults (FR-7.6).
            if "category" not in data.model_fields_set:
                values["category"] = suggestion.category
            if "priority" not in data.model_fields_set:
                values["priority"] = suggestion.priority
        return Ticket(
            **values,
            id=uuid4(),
            created_at=now,
            updated_at=now,
            resolved_at=now if data.status in RESOLVED_STATUSES else None,
            classification=classification,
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
        overridden = False

        def change(current: Ticket) -> Ticket:
            nonlocal overridden
            updated_at = self._next_time(current)
            overridden = (data.category, data.priority) != (current.category, current.priority)
            return Ticket(
                **data.model_dump(),
                id=current.id,
                created_at=current.created_at,
                updated_at=updated_at,
                resolved_at=self._resolved_at(current, data.status, updated_at),
                classification=(
                    override(current.classification, updated_at)
                    if overridden
                    else current.classification
                ),
            )

        ticket = self._store.update(ticket_id, change)
        if overridden:
            log_decision(ticket)
        return ticket

    def classify(self, ticket_id: UUID) -> Suggestion:
        """Apply the suggestion; it replaces an earlier override (FR-7.8)."""
        suggestion: Suggestion

        def change(current: Ticket) -> Ticket:
            # Under the lock, so the result belongs to the text it is stored with (§4.2).
            nonlocal suggestion
            updated_at = self._next_time(current)
            suggestion = classify(current.subject, current.description)
            return current.model_copy(
                update={
                    "category": suggestion.category,
                    "priority": suggestion.priority,
                    "updated_at": updated_at,
                    "classification": classified(suggestion, updated_at),
                }
            )

        log_decision(self._store.update(ticket_id, change))
        return suggestion

    def delete(self, ticket_id: UUID) -> None:
        self._store.delete(ticket_id)

    def _next_time(self, current: Ticket) -> datetime:
        """Strictly increasing even if the clock stands still or goes back (FR-3.3)."""
        return max(self._clock(), current.updated_at + TIME_STEP)

    @staticmethod
    def _resolved_at(current: Ticket, status: Status, now: datetime) -> datetime | None:
        if status not in RESOLVED_STATUSES:
            return None
        return current.resolved_at if current.status in RESOLVED_STATUSES else now


def classified(suggestion: Suggestion, now: datetime) -> Classification:
    return Classification(
        **suggestion.model_dump(),
        source=ClassificationSource.AUTO,
        classified_at=now,
        overridden_at=None,
    )


def override(current: Classification | None, now: datetime) -> Classification:
    """Keep the suggestion, if there is one, and mark it as replaced by an agent (D26)."""
    if current is None:
        return Classification(
            category=None,
            priority=None,
            confidence=0,
            reasoning="Set manually",
            keywords_found=(),
            source=ClassificationSource.MANUAL,
            classified_at=None,
            overridden_at=now,
        )
    return current.model_copy(update={"source": ClassificationSource.MANUAL, "overridden_at": now})
