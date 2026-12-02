"""TicketStore: atomic operations and order (AD-3)."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from ticket_system.models import Ticket
from ticket_system.store import TicketNotFoundError, TicketStore

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_ticket(created_at: datetime = NOW, tags: tuple[str, ...] = ()) -> Ticket:
    return Ticket(
        id=uuid4(),
        customer_id="C-1",
        customer_email="jo@example.com",
        customer_name="Jo",
        subject="Subject",
        description="Description",
        category="other",
        priority="medium",
        status="new",
        tags=tags,
        created_at=created_at,
        updated_at=created_at,
        resolved_at=None,
    )


def test_list_is_newest_first_then_last_added_first() -> None:
    store = TicketStore()
    older, first, second = make_ticket(NOW - timedelta(days=1)), make_ticket(), make_ticket()
    store.add_many([first, second])
    store.add(older)
    assert store.list() == [second, first, older]


def test_updating_does_not_change_the_position() -> None:
    store = TicketStore()
    first, second = make_ticket(), make_ticket()
    store.add_many([first, second])
    store.update(first.id, lambda ticket: ticket.model_copy(update={"tags": ("new",)}))
    assert [ticket.id for ticket in store.list()] == [second.id, first.id]


@pytest.mark.parametrize("operation", ["get", "update", "delete"])
def test_unknown_id(operation: str) -> None:
    store = TicketStore()
    arguments: list[object] = [uuid4()]
    if operation == "update":
        arguments.append(lambda ticket: ticket)
    with pytest.raises(TicketNotFoundError):
        getattr(store, operation)(*arguments)


def test_failed_change_keeps_the_ticket() -> None:
    store = TicketStore()
    ticket = make_ticket()
    store.add(ticket)

    def fail(_: Ticket) -> Ticket:
        raise RuntimeError

    with pytest.raises(RuntimeError):
        store.update(ticket.id, fail)
    assert store.get(ticket.id) == ticket


def test_simultaneous_updates_lose_nothing() -> None:
    # The delay between reading and writing makes this fail if update() does not hold the lock.
    store = TicketStore()
    ticket = make_ticket()
    store.add(ticket)

    def append(tag: str) -> None:
        def change(current: Ticket) -> Ticket:
            time.sleep(0.005)
            return current.model_copy(update={"tags": (*current.tags, tag)})

        store.update(ticket.id, change)

    tags = {f"tag-{number}" for number in range(20)}
    with ThreadPoolExecutor(max_workers=20) as pool:
        list(pool.map(append, tags))
    assert set(store.get(ticket.id).tags) == tags


def test_stores_are_independent() -> None:
    TicketStore().add(make_ticket())
    with pytest.raises(TicketNotFoundError):
        TicketStore().get(UUID(int=0))
    assert TicketStore().list() == []
