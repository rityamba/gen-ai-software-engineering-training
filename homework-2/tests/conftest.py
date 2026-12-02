"""Shared fixtures: an application per test, its clock and a valid payload."""

import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier, Thread
from typing import Any

import httpx
import pytest
import uvicorn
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
def server(app: FastAPI) -> Iterator[str]:
    """The address of the app on a real port, where requests can overlap."""
    config = uvicorn.Config(app, port=0, lifespan="off", log_config=None, access_log=False)
    running = uvicorn.Server(config)
    thread = Thread(target=running.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not running.started:
            assert thread.is_alive() and time.monotonic() < deadline, "The server did not start"
            time.sleep(0.01)
        yield f"http://127.0.0.1:{running.servers[0].sockets[0].getsockname()[1]}"
    finally:
        running.should_exit = True
        thread.join(timeout=10)


@pytest.fixture
def http(server: str) -> Iterator[httpx.Client]:
    """A client of the real server; it can be shared by threads."""
    # trust_env=False: a proxy of the environment must not come between.
    with httpx.Client(base_url=server, timeout=30, trust_env=False) as http_client:
        yield http_client


def simultaneously[T](calls: Sequence[Callable[[], T]]) -> list[T]:
    """Run every call in its own thread, all released at the same moment; results in order."""
    barrier = Barrier(len(calls), timeout=10)

    def run(call: Callable[[], T]) -> T:
        barrier.wait()
        return call()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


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
