"""The demo: sample data and every request of demo/sample-requests.http (FR-10.2)."""

import importlib.util
import json
import re
import socket
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest

DEMO = Path(__file__).parents[1] / "demo"
REQUESTS = DEMO / "sample-requests.http"
CREATED = {"classified"}


def load_seed() -> ModuleType:
    spec = importlib.util.spec_from_file_location("seed", DEMO / "seed.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


seed = load_seed()


def test_the_sample_data_is_100_classified_tickets(http: httpx.Client) -> None:
    assert seed.seed(http) == 100
    tickets = http.get("/tickets").json()
    assert len(tickets) == 100
    assert all(ticket["classification"] for ticket in tickets)


def test_a_file_with_failed_records_is_reported(
    http: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seed, "SAMPLES", ("invalid/mixed_records.csv",))
    with pytest.raises(seed.SeedError, match=r"mixed_records\.csv"):
        seed.seed(http)


def test_the_script_loads_the_data_and_tells_whether_the_service_is_up(
    server: str, http: httpx.Client, capsys: pytest.CaptureFixture[str]
) -> None:
    assert seed.main(["--check", server]) == 0
    assert http.get("/tickets").json() == []
    assert seed.main([server]) == 0
    assert "Loaded 100 sample tickets" in capsys.readouterr().out
    # Port 9 is reserved for a service that nobody runs.
    assert seed.main(["--check", "http://127.0.0.1:9"]) == 1
    assert seed.main(["http://127.0.0.1:9"]) == 1
    assert "Is the service running?" in capsys.readouterr().err


def test_a_service_that_does_not_answer_is_not_up() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        start = time.monotonic()
        assert seed.main(["--check", f"http://127.0.0.1:{silent.getsockname()[1]}"]) == 1
        assert time.monotonic() - start < 2


@pytest.mark.parametrize("arguments", [[], ["--check"]])
def test_an_invalid_address_is_reported(
    capsys: pytest.CaptureFixture[str], arguments: list[str]
) -> None:
    assert seed.main([*arguments, "http://127.0.0.1:x"]) == 1
    assert "Cannot reach http://127.0.0.1:x" in capsys.readouterr().err


def test_every_sample_request_gives_the_expected_answer(http: httpx.Client) -> None:
    seed.seed(http)
    text = REQUESTS.read_text()
    blocks = re.split(r"^### ", text, flags=re.MULTILINE)[1:]
    assert len(blocks) == 17
    answers: dict[str, Any] = {}
    for block in blocks:
        title, *lines = block.strip().splitlines()
        expected = next(line for line in lines if line.startswith("# Expected: "))
        name = next((line.split()[-1] for line in lines if line.startswith("# @name ")), None)
        response = send(http, [line for line in lines if not line.startswith("# ")], answers)
        verify(title, expected.removeprefix("# Expected: "), response)
        if name:
            answers[name] = response.json()
    assert set(answers) == CREATED


def send(http: httpx.Client, lines: list[str], answers: dict[str, Any]) -> httpx.Response:
    def resolve(match: re.Match[str]) -> str:
        return answers[match[1]][match[2]]

    method, url = lines[0].split()
    url = re.sub(r"{{(\w+)\.response\.body\.\$\.(\w+)}}", resolve, url)
    url = url.replace("{{baseUrl}}", "")
    blank = lines.index("") if "" in lines else len(lines)
    headers = dict(line.split(": ", 1) for line in lines[1:blank])
    body = b"\r\n".join(
        (DEMO / line.removeprefix("< ")).read_bytes() if line.startswith("< ") else line.encode()
        for line in lines[blank + 1 :]
    )
    return http.request(method, url, headers=headers, content=body)


def verify(title: str, expected: str, response: httpx.Response) -> None:
    answer = f"{title}: {response.status_code} {response.text[:300]}"
    assert response.status_code == int(expected[:3]), answer
    rest = expected[3:].strip()
    if match := re.fullmatch(r", (\d+) items", rest):
        assert len(response.json()) == int(match[1]), answer
    elif rest:
        wanted = json.loads(rest)
        assert wanted == {key: response.json().get(key) for key in wanted}, answer
