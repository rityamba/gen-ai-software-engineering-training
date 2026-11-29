"""Shared fixtures: an application per test, its clock and a valid payload."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ticket_system.app import create_app
from ticket_system.config import Config

Payload = dict[str, Any]


class FakeClock:
    """Stands still until a test moves it."""

    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, 12, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def app(clock: FakeClock) -> FastAPI:
    return create_app(Config(), clock)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def payload() -> Payload:
    """Only the required fields (D11)."""
    return {
        "customer_id": "C-1",
        "customer_email": "jo@example.com",
        "customer_name": "Jo Smith",
        "subject": "Cannot print",
        "description": "The printer stays silent.",
    }


@pytest.fixture
def update_payload(payload: Payload) -> Payload:
    """Required fields of an update (D15)."""
    return {**payload, "category": "other", "priority": "medium", "status": "new"}


@pytest.fixture
def create(client: TestClient, payload: Payload) -> Callable[..., Payload]:
    """Create a ticket over HTTP; keyword arguments replace or add fields."""

    def _create(**fields: Any) -> Payload:
        response = client.post("/tickets", json=payload | fields)
        assert response.status_code == 201, response.text
        return response.json()

    return _create
