"""Shared fixtures: an application per test, its clock and a valid payload."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

from ticket_system.app import create_app
from ticket_system.config import Config

Payload = dict[str, Any]
Upload = Callable[..., Response]

FIXTURES = Path(__file__).parent / "fixtures"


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


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def file_problem(response: Response) -> str:
    """The messages of a file rejected as a whole; it always names the field `file`."""
    assert response.status_code == 400, response.text
    body = response.json()
    assert body["error"] == "Validation failed"
    assert {detail["field"] for detail in body["details"]} == {"file"}
    return "; ".join(detail["message"] for detail in body["details"])


def failures(response: Response) -> dict[int, set[str]]:
    """Fields of every failed record by its number; the counts must agree."""
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == body["successful"] + body["failed"]
    assert body["failed"] == len(body["errors"])
    return {
        error["record"]: {detail["field"] for detail in error["details"]}
        for error in body["errors"]
    }


@pytest.fixture
def upload(client: TestClient) -> Upload:
    """Import a file over HTTP."""

    def _upload(name: str, content: bytes | str) -> Response:
        data = content.encode() if isinstance(content, str) else content
        return client.post("/tickets/import", files={"file": (name, data)})

    return _upload


@pytest.fixture
def stored(client: TestClient) -> Callable[[], list[Payload]]:
    """Every stored ticket, oldest first."""
    return lambda: client.get("/tickets").json()[::-1]
