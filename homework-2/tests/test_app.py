"""Phase 0: health check, configuration and the error contract (D2)."""

import logging
import subprocess
import sys
from collections.abc import Iterator

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from ticket_system.app import create_app
from ticket_system.config import Config, load_config


class Payload(BaseModel):
    name: str
    count: int


@pytest.fixture
def app() -> FastAPI:
    return create_app(Config())


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route_is_404(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json() == {"error": "Not Found"}


def test_wrong_method_is_405_and_keeps_the_allow_header(client: TestClient) -> None:
    response = client.post("/health")
    assert response.status_code == 405
    assert response.json() == {"error": "Method Not Allowed"}
    assert response.headers["allow"] == "GET"


def test_validation_lists_every_problem_as_400(app: FastAPI, client: TestClient) -> None:
    @app.post("/probe")
    def probe(payload: Payload) -> None: ...

    response = client.post("/probe", json={"count": "private-value"})
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "Validation failed"
    assert {detail["field"] for detail in body["details"]} == {"name", "count"}
    assert "private-value" not in response.text


@pytest.mark.parametrize(
    ("content", "message"),
    [("{bad", "Malformed JSON"), ("", "Field required")],
)
def test_unreadable_body_is_400(
    app: FastAPI, client: TestClient, content: str, message: str
) -> None:
    @app.post("/probe")
    def probe(payload: Payload) -> None: ...

    response = client.post("/probe", content=content, headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert response.json()["details"] == [{"field": "body", "message": message}]


def test_invalid_query_parameter_names_the_parameter(app: FastAPI, client: TestClient) -> None:
    @app.get("/probe")
    def probe(limit: int) -> None: ...

    response = client.get("/probe?limit=abc")
    assert response.status_code == 400
    assert response.json()["details"][0]["field"] == "limit"


def test_http_error_uses_the_contract(app: FastAPI, client: TestClient) -> None:
    @app.get("/probe")
    def probe() -> None:
        raise HTTPException(404, "Ticket not found")

    response = client.get("/probe")
    assert response.status_code == 404
    assert response.json() == {"error": "Ticket not found"}


def test_unexpected_error_hides_internals_but_is_logged(
    app: FastAPI, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    @app.get("/probe")
    def probe() -> None:
        raise RuntimeError("secret detail")

    with caplog.at_level(logging.ERROR, logger="ticket_system"):
        response = client.get("/probe")
    assert response.status_code == 500
    assert response.json() == {"error": "Internal server error"}
    assert "secret detail" in caplog.text


def test_config_defaults_and_normalises_the_log_level() -> None:
    assert load_config({}).log_level == "INFO"
    assert load_config({"LOG_LEVEL": "debug"}).log_level == "DEBUG"


def test_config_rejects_an_unknown_log_level() -> None:
    with pytest.raises(ValueError, match="LOG_LEVEL"):
        load_config({"LOG_LEVEL": "loud"})


def test_application_logs_reach_stderr_once_in_a_real_process() -> None:
    # caplog adds its own handler, so only a separate process proves the output exists.
    code = (
        "import logging\n"
        "from ticket_system.app import create_app\n"
        "create_app(); create_app()\n"
        "logging.getLogger('ticket_system.probe').info('visible')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stderr.count("INFO ticket_system.probe visible") == 1


def test_a_failing_log_write_does_not_break_the_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenStream:
        def write(self, _: str) -> int:
            raise OSError("closed")

        def flush(self) -> None: ...

    create_app(Config())
    monkeypatch.setattr(logging, "raiseExceptions", False)
    monkeypatch.setattr(sys, "stderr", BrokenStream())
    logging.getLogger("ticket_system.probe").info("lost")
