"""The UI is served next to the API without changing its outcomes (D10, FR-9.2)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ticket_system.app import create_app
from ticket_system.config import Config, load_config


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<title>Tickets</title>")
    (folder / "assets" / "app-1.js").write_text("run()")
    (folder / "private.txt").write_text("private")
    (tmp_path / "secret.txt").write_text("secret")
    return folder


@pytest.fixture
def ui(dist: Path) -> TestClient:
    return TestClient(create_app(Config(frontend_dist=dist)), raise_server_exceptions=False)


def without_build(tmp_path: Path) -> TestClient:
    return TestClient(create_app(Config(frontend_dist=tmp_path / "missing")))


def test_root_is_the_page_and_is_checked_for_updates(ui: TestClient) -> None:
    response = ui.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert response.text == "<title>Tickets</title>"


def test_assets_are_served_and_cached(ui: TestClient) -> None:
    response = ui.get("/assets/app-1.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert "immutable" in response.headers["cache-control"]
    assert response.text == "run()"


@pytest.mark.parametrize(
    "path",
    [
        "/nope",
        "/index.html",
        "/private.txt",
        "/tickets/",
        "/assets",
        "/assets/",
        "/assets/missing.js",
        "/assets/..%2fprivate.txt",
        "/assets/%2e%2e/%2e%2e/secret.txt",
        "/assets/..%2f..%2fsecret.txt",
        "/assets/%00",
        "/assets/" + "a" * 300,
    ],
)
def test_other_paths_are_404_in_the_error_format(ui: TestClient, path: str) -> None:
    response = ui.get(path)
    assert response.status_code == 404
    assert response.json() in ({"error": "Not Found"}, {"error": "Ticket not found"})


@pytest.mark.parametrize(
    ("method", "path", "allow"),
    [
        ("POST", "/", "GET"),
        ("DELETE", "/assets/app-1.js", "GET"),
        ("POST", "/health", "GET"),
        ("DELETE", "/tickets", "GET, POST"),
        ("POST", "/tickets/x", "DELETE, GET, PUT"),
    ],
)
def test_wrong_method_is_405_with_the_methods_of_the_path(
    ui: TestClient, method: str, path: str, allow: str
) -> None:
    response = ui.request(method, path)
    assert response.status_code == 405
    assert response.json() == {"error": "Method Not Allowed"}
    assert response.headers["allow"] == allow


def test_unknown_post_is_404(ui: TestClient) -> None:
    assert ui.post("/nope").status_code == 404


def test_the_api_works_next_to_the_page(ui: TestClient) -> None:
    assert ui.get("/health").json() == {"status": "ok"}
    assert ui.get("/tickets").json() == []


def test_the_ui_is_not_part_of_the_api_document(ui: TestClient) -> None:
    assert set(ui.get("/openapi.json").json()["paths"]).isdisjoint({"/", "/assets/{path}"})


@pytest.mark.parametrize("path", ["/", "/assets/app-1.js"])
def test_without_a_build_only_the_api_works(tmp_path: Path, path: str) -> None:
    client = without_build(tmp_path)
    assert client.get("/health").status_code == 200
    for method in ("GET", "POST"):
        response = client.request(method, path)
        assert response.status_code == 404
        assert response.json() == {"error": "Not Found"}


def test_the_configured_build_is_the_one_vite_writes() -> None:
    project = Path(__file__).parents[1]
    assert load_config({}).frontend_dist == project / "frontend" / "dist"
