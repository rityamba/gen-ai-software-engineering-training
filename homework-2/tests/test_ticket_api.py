"""Ticket endpoints over HTTP (FR-1 to FR-4, FR-5.5 to FR-5.7, FR-9)."""

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from conftest import FakeClock
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ticket_system.app import create_app
from ticket_system.config import Config

Payload = dict[str, Any]
Create = Callable[..., Payload]

START = "2026-01-01T12:00:00Z"
NOT_FOUND = {"error": "Ticket not found"}
JSON = {"Content-Type": "application/json"}

MALFORMED_IDS = [
    "1",
    "not-a-uuid",
    "6f1e1c1a9a534c5e8a0e0f6d0d8f2b11",
    "urn:uuid:" + str(UUID(int=1)),
]


def time_of(value: str) -> datetime:
    return datetime.fromisoformat(value)


def fields_of(response: Any) -> set[str]:
    assert response.status_code == 400, response.text
    body = response.json()
    assert body["error"] == "Validation failed"
    return {detail["field"] for detail in body["details"]}


# Create


def test_create_returns_the_ticket_with_defaults(client: TestClient, payload: Payload) -> None:
    response = client.post("/tickets", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert response.headers["location"] == f"/tickets/{body['id']}"
    assert str(UUID(body.pop("id"))) in response.headers["location"]
    assert body == payload | {
        "category": "other",
        "priority": "medium",
        "status": "new",
        "assigned_to": None,
        "tags": [],
        "metadata": {"source": "api", "browser": None, "device_type": None},
        "created_at": START,
        "updated_at": START,
        "resolved_at": None,
        "classification": None,
    }


def test_create_keeps_every_supplied_field(client: TestClient, payload: Payload) -> None:
    supplied = payload | {
        "category": "bug_report",
        "priority": "urgent",
        "status": "waiting_customer",
        "assigned_to": "al",
        "tags": ["vip", "printer"],
        "metadata": {"source": "phone", "browser": "Firefox", "device_type": "tablet"},
    }
    body = client.post("/tickets", json=supplied).json()
    assert supplied.items() <= body.items()
    assert client.get(f"/tickets/{body['id']}").json() == body


@pytest.mark.parametrize("status", ["resolved", "closed"])
def test_created_as_resolved_has_a_resolution_time(create: Create, status: str) -> None:
    ticket = create(status=status)
    assert ticket["resolved_at"] == ticket["created_at"] == START


@pytest.mark.parametrize("status", ["new", "in_progress", "waiting_customer"])
def test_created_in_an_open_status_has_no_resolution_time(create: Create, status: str) -> None:
    ticket = create(status=status)
    assert (ticket["status"], ticket["resolved_at"]) == (status, None)


def test_invalid_create_reports_every_problem_and_stores_nothing(client: TestClient) -> None:
    response = client.post(
        "/tickets",
        json={
            "customer_email": "private",
            "customer_name": " ",
            "subject": "",
            "description": "short",
            "priority": "soon",
            "tags": [""],
            "metadata": {"source": "fax"},
            "typo": 1,
        },
    )
    assert fields_of(response) == {
        "customer_id",
        "customer_email",
        "customer_name",
        "subject",
        "description",
        "priority",
        "tags.0",
        "metadata.source",
        "typo",
    }
    assert "private" not in response.text
    assert "fax" not in response.text
    assert client.get("/tickets").json() == []


def test_create_names_every_server_owned_field(client: TestClient, payload: Payload) -> None:
    owned = {"id", "created_at", "updated_at", "resolved_at", "classification"}
    assert fields_of(client.post("/tickets", json=payload | dict.fromkeys(owned))) == owned


@pytest.mark.parametrize(
    "content",
    [b"{bad", b"[" * 100_000, b'{"subject": ' + b"9" * 5000 + b"}", b'{"subject": "\xff"}'],
    ids=["syntax", "nesting", "huge number", "not UTF-8"],
)
def test_unparsable_json_is_a_validation_error(client: TestClient, content: bytes) -> None:
    response = client.post("/tickets", content=content, headers=JSON)
    assert response.status_code == 400
    assert response.json() == {
        "error": "Validation failed",
        "details": [{"field": "body", "message": "Malformed JSON"}],
    }


@pytest.mark.parametrize("content", [b"[]", b"null", b'"text"', b"", b'{"\\ud800": 1}'])
def test_body_that_is_not_an_object_is_a_validation_error(
    client: TestClient, content: bytes
) -> None:
    assert fields_of(client.post("/tickets", content=content, headers=JSON)) == {"body"}


def test_invalid_unicode_is_rejected_by_field(client: TestClient, payload: Payload) -> None:
    content = b'{"subject": "\\ud800"}'
    assert "subject" in fields_of(client.post("/tickets", content=content, headers=JSON))


def test_times_are_utc_without_an_injected_clock(payload: Payload) -> None:
    before = datetime.now(UTC)
    with TestClient(create_app(Config())) as client:
        ticket = client.post("/tickets", json=payload).json()
    assert before <= time_of(ticket["created_at"]) <= datetime.now(UTC)


@pytest.mark.parametrize(
    "content", [b'{"category": "\\ud800"}', b'{"metadata": {"\\ud800": 1}}'], ids=["enum", "key"]
)
def test_invalid_unicode_in_an_enum_or_a_nested_key_is_a_validation_error(
    client: TestClient, content: bytes
) -> None:
    fields = fields_of(client.post("/tickets", content=content, headers=JSON))
    assert fields & {"category", "metadata"}


# Read and list


def test_list_is_newest_first(client: TestClient, create: Create, clock: FakeClock) -> None:
    assert client.get("/tickets").json() == []
    first = create()
    second = create()  # the same moment
    clock.advance(1)
    third = create()
    assert client.get("/tickets").json() == [third, second, first]


@pytest.mark.parametrize(
    ("field", "wanted", "other"),
    [
        ("category", "billing_question", "other"),
        ("priority", "urgent", "low"),
        ("status", "in_progress", "new"),
        ("assigned_to", "al", "Al"),
        ("customer_id", "C-7", "C-77"),
    ],
)
def test_each_filter_matches_exactly(
    client: TestClient, create: Create, field: str, wanted: str, other: str
) -> None:
    match = create(**{field: wanted})
    create(**{field: other})
    create()
    assert client.get("/tickets", params={field: wanted}).json() == [match]


def test_filters_combine_with_and(client: TestClient, create: Create) -> None:
    both = create(category="billing_question", priority="urgent")
    create(category="billing_question", priority="low")
    create(category="other", priority="urgent")
    query = {"category": "billing_question", "priority": "urgent"}
    assert client.get("/tickets", params=query).json() == [both]
    assert client.get("/tickets", params=query | {"status": "closed"}).json() == []


def test_all_filters_together(client: TestClient, create: Create) -> None:
    query = {
        "category": "bug_report",
        "priority": "high",
        "status": "in_progress",
        "assigned_to": "al",
        "customer_id": "C-7",
    }
    match = create(**query)
    for field in query:
        create(**{key: value for key, value in query.items() if key != field})
    assert client.get("/tickets", params=query).json() == [match]


@pytest.mark.parametrize("field", ["category", "priority", "status", "assigned_to", "customer_id"])
@pytest.mark.parametrize("value", ["", "%20"])
def test_empty_filter_is_invalid(client: TestClient, field: str, value: str) -> None:
    assert fields_of(client.get(f"/tickets?{field}={value}")) == {field}


@pytest.mark.parametrize("field", ["category", "priority", "status"])
def test_filter_with_an_unknown_value_is_invalid(client: TestClient, field: str) -> None:
    assert fields_of(client.get(f"/tickets?{field}=private")) == {field}
    assert "private" not in client.get(f"/tickets?{field}=private").text


def test_unknown_filter_is_invalid(client: TestClient) -> None:
    assert fields_of(client.get("/tickets?limit=5&status=new")) == {"limit"}


def test_repeated_filter_is_reported_with_every_other_problem(client: TestClient) -> None:
    assert fields_of(client.get("/tickets?status=new&status=new")) == {"status"}
    query = "status=new&status=closed&priority=soon&limit=5"
    assert fields_of(client.get(f"/tickets?{query}")) == {"status", "priority", "limit"}


def test_get_returns_the_ticket(client: TestClient, create: Create) -> None:
    ticket = create()
    create()
    response = client.get(f"/tickets/{ticket['id']}")
    assert response.status_code == 200
    assert response.json() == ticket
    assert client.get(f"/tickets/{ticket['id'].upper()}").json() == ticket


@pytest.mark.parametrize("ticket_id", [str(uuid4()), *MALFORMED_IDS])
@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_unknown_or_malformed_id_is_not_found(
    client: TestClient, update_payload: Payload, method: str, ticket_id: str
) -> None:
    body = update_payload if method == "PUT" else None
    response = client.request(method, f"/tickets/{ticket_id}", json=body)
    assert response.status_code == 404
    assert response.json() == NOT_FOUND


# Update


def test_update_replaces_all_editable_fields(
    client: TestClient, create: Create, update_payload: Payload, clock: FakeClock
) -> None:
    ticket = create(
        assigned_to="al", tags=["vip"], metadata={"source": "chat", "device_type": "mobile"}
    )
    clock.advance(5)
    new = update_payload | {
        "customer_id": "C-2",
        "customer_email": "al@example.com",
        "customer_name": "Al",
        "subject": "New subject",
        "description": "New description",
        "category": "bug_report",
        "priority": "high",
        "status": "in_progress",
    }
    response = client.put(f"/tickets/{ticket['id']}", json=new)
    assert response.status_code == 200
    assert response.json() == new | {
        "assigned_to": None,
        "tags": [],
        "metadata": {"source": "api", "browser": None, "device_type": None},
        "id": ticket["id"],
        "created_at": START,
        "updated_at": "2026-01-01T12:00:05Z",
        "resolved_at": None,
        # Phase 3: changing category or priority is a manual override (FR-7.8).
        "classification": {
            "category": None,
            "priority": None,
            "confidence": 0,
            "reasoning": "Set manually",
            "keywords_found": [],
            "source": "manual",
            "classified_at": None,
            "overridden_at": "2026-01-01T12:00:05Z",
        },
    }
    assert client.get(f"/tickets/{ticket['id']}").json() == response.json()


@pytest.mark.parametrize("seconds", [0, -60])
def test_updated_at_increases_even_if_the_clock_does_not(
    client: TestClient, create: Create, update_payload: Payload, clock: FakeClock, seconds: int
) -> None:
    ticket = create()
    url = f"/tickets/{ticket['id']}"
    clock.advance(seconds)
    times = [time_of(ticket["updated_at"])]
    for _ in range(3):
        times.append(time_of(client.put(url, json=update_payload).json()["updated_at"]))
    assert times == sorted(set(times))


def test_resolution_time_follows_the_status(
    client: TestClient, create: Create, update_payload: Payload, clock: FakeClock
) -> None:
    url = f"/tickets/{create()['id']}"

    def move_to(status: str) -> Payload:
        clock.advance(10)
        return client.put(url, json=update_payload | {"status": status}).json()

    assert move_to("in_progress")["resolved_at"] is None
    resolved = move_to("resolved")
    assert resolved["resolved_at"] == resolved["updated_at"] == "2026-01-01T12:00:20Z"
    # Kept while the ticket stays in either resolved status.
    for status in ("resolved", "closed", "resolved"):
        assert move_to(status)["resolved_at"] == resolved["resolved_at"]
    assert move_to("waiting_customer")["resolved_at"] is None
    closed = move_to("closed")
    assert closed["resolved_at"] == closed["updated_at"] > resolved["resolved_at"]


def test_any_status_can_change_to_any_other(
    client: TestClient, create: Create, update_payload: Payload
) -> None:
    statuses = ["new", "in_progress", "waiting_customer", "resolved", "closed"]
    for before in statuses:
        url = f"/tickets/{create(status=before)['id']}"
        for after in statuses:
            client.put(url, json=update_payload | {"status": before})
            response = client.put(url, json=update_payload | {"status": after})
            assert (response.status_code, response.json()["status"]) == (200, after)


def test_invalid_update_reports_every_problem_and_changes_nothing(
    client: TestClient, create: Create, update_payload: Payload
) -> None:
    ticket = create()
    url = f"/tickets/{ticket['id']}"
    del update_payload["status"]
    invalid = update_payload | {"subject": "", "id": ticket["id"], "created_at": START}
    assert fields_of(client.put(url, json=invalid)) == {"status", "subject", "id", "created_at"}
    assert client.get(url).json() == ticket


@pytest.mark.parametrize("ticket_id", [str(uuid4()), "not-a-uuid"])
def test_invalid_body_is_reported_before_an_unknown_id(client: TestClient, ticket_id: str) -> None:
    assert "subject" in fields_of(client.put(f"/tickets/{ticket_id}", json={}))


# Delete


def test_delete_removes_only_that_ticket(client: TestClient, create: Create) -> None:
    kept, ticket = create(), create()
    url = f"/tickets/{ticket['id']}"
    response = client.delete(url)
    assert (response.status_code, response.content) == (204, b"")
    assert client.get("/tickets").json() == [kept]
    for method in ("GET", "DELETE"):
        response = client.request(method, url)
        assert (response.status_code, response.json()) == (404, NOT_FOUND)


# The API as a whole


@pytest.mark.parametrize(
    ("path", "allow"),
    [
        ("/tickets", "GET, POST"),
        ("/tickets/1", "DELETE, GET, PUT"),
        ("/tickets/1/auto-classify", "POST"),
    ],
)
def test_wrong_method_names_every_allowed_method(client: TestClient, path: str, allow: str) -> None:
    response = client.patch(path)
    assert (response.status_code, response.json()) == (405, {"error": "Method Not Allowed"})
    assert response.headers["allow"] == allow


@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_trailing_slash_is_an_unknown_route(client: TestClient, method: str) -> None:
    response = client.request(method, "/tickets/", follow_redirects=False)
    assert (response.status_code, response.json()) == (404, {"error": "Not Found"})


def test_openapi_documents_400_instead_of_422(client: TestClient, app: FastAPI) -> None:
    document = client.get("/openapi.json").json()
    documented = {
        f"{method.upper()} {path}": set(operation["responses"])
        for path, operations in document["paths"].items()
        for method, operation in operations.items()
    }
    assert documented == {
        "GET /health": {"200"},
        "POST /tickets": {"201", "400"},
        "POST /tickets/import": {"200", "400", "413", "415"},
        "GET /tickets": {"200", "400"},
        "GET /tickets/{ticket_id}": {"200", "404"},
        "PUT /tickets/{ticket_id}": {"200", "400", "404"},
        "DELETE /tickets/{ticket_id}": {"204", "404"},
        "POST /tickets/{ticket_id}/auto-classify": {"200", "404"},
    }
    assert "HTTPValidationError" not in document["components"]["schemas"]
    assert app.openapi() == document


# Import: statuses and the upload itself (FR-6.5, FR-6.6). The formats have their own files.

MULTIPART = {"Content-Type": "multipart/form-data; boundary=X"}
PART = 'Content-Disposition: form-data; name="{}"; filename="{}"\r\n\r\n'


def part(name: str = "file", filename: str = "a.json", content: str = "[1]") -> str:
    return f"--X\r\n{PART.format(name, filename)}{content}\r\n"


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        (part() + "--X--\r\n", "multipart/form-data"),
        ("garbage", MULTIPART["Content-Type"]),
        ("", MULTIPART["Content-Type"]),
        (part()[:-2], MULTIPART["Content-Type"]),
        ("--X\r\nContent-Disposition: form-data\r\n\r\n1\r\n--X--\r\n", MULTIPART["Content-Type"]),
        (part(name="other") + "--X--\r\n", MULTIPART["Content-Type"]),
        (part(filename="") + "--X--\r\n", MULTIPART["Content-Type"]),
        (part() + part() + "--X--\r\n", MULTIPART["Content-Type"]),
        (
            part() + '--X\r\nContent-Disposition: form-data; name="note"\r\n\r\n1\r\n--X--\r\n',
            MULTIPART["Content-Type"],
        ),
        (
            '--X\r\nContent-Disposition: form-data; name="file"\r\n\r\n[1]\r\n--X--\r\n',
            MULTIPART["Content-Type"],
        ),
        (part() + "--X--\r\n", "multipart/form-data; boundary=X; charset=undefined"),
        ("[1]", "application/json"),
        ("file=a.json", "application/x-www-form-urlencoded"),
    ],
    ids=[
        "no boundary",
        "garbage",
        "empty",
        "truncated",
        "no part name",
        "other name",
        "no file name",
        "two files",
        "extra part",
        "text part",
        "bad charset",
        "json body",
        "urlencoded body",
    ],
)
def test_import_without_exactly_one_file_names_the_field(
    client: TestClient, body: str, content_type: str
) -> None:
    response = client.post("/tickets/import", content=body, headers={"Content-Type": content_type})
    assert fields_of(response) == {"file"}
    assert "Malformed JSON" not in response.text
    assert client.get("/tickets").json() == []


@pytest.mark.parametrize("name", ["A.CSV", "a.Json", "archive.v1.xml"])
def test_import_accepts_the_extension_in_any_case(client: TestClient, name: str) -> None:
    # 400 and not 415: the format is known, the content is not a file of this format.
    response = client.post("/tickets/import", files={"file": (name, b"")})
    assert fields_of(response) == {"file"}


@pytest.mark.parametrize("name", ["a.txt", "csv", "a.csv.gz", "a.csv "])
def test_import_of_an_unsupported_format_is_415(client: TestClient, name: str) -> None:
    response = client.post("/tickets/import", files={"file": (name, b"[1]")})
    assert response.status_code == 415
    assert response.json() == {"error": "Unsupported format: use a .csv, .json or .xml file"}


def test_import_accepts_exactly_5_mb_and_rejects_one_byte_more(
    client: TestClient, payload: Payload
) -> None:
    content = json.dumps([payload]).encode().ljust(5 * 1024 * 1024)
    accepted = client.post("/tickets/import", files={"file": ("a.json", content)})
    assert accepted.json()["successful"] == 1
    rejected = client.post("/tickets/import", files={"file": ("a.json", content + b" ")})
    assert rejected.status_code == 413
    assert rejected.json() == {"error": "Too large: the limit is 5 MB"}
    assert len(client.get("/tickets").json()) == 1


def test_too_large_is_reported_before_an_unsupported_format(client: TestClient) -> None:
    content = b" " * (5 * 1024 * 1024 + 1)
    assert client.post("/tickets/import", files={"file": ("a.txt", content)}).status_code == 413


@pytest.mark.parametrize("declared", [True, False])
@pytest.mark.parametrize(
    ("path", "content_type"),
    [("/tickets", JSON["Content-Type"]), ("/tickets/import", MULTIPART["Content-Type"])],
)
def test_a_body_over_the_limit_is_413_with_or_without_its_length(
    client: TestClient, path: str, content_type: str, declared: bool
) -> None:
    def chunks() -> Iterator[bytes]:
        yield part().encode() if "multipart" in content_type else b" "
        yield from [b" " * 1024 * 1024] * 6

    body = b"".join(chunks()) if declared else chunks()
    response = client.post(path, content=body, headers={"Content-Type": content_type})
    assert response.status_code == 413
    assert response.json() == {"error": "Too large: the limit is 5 MB"}


def test_import_is_documented_as_multipart(client: TestClient) -> None:
    operation = client.get("/openapi.json").json()["paths"]["/tickets/import"]["post"]
    assert set(operation["responses"]) == {"200", "400", "413", "415"}
    assert "file" in str(operation["requestBody"]["content"]["multipart/form-data"])
