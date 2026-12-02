"""End-to-end workflows over HTTP, and requests that overlap on a real server (Task 6)."""

import csv
import io
import time
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from functools import partial
from itertools import product
from threading import Event
from typing import Any

import httpx
import pytest
from conftest import FakeClock, failures, file_problem, fixture_bytes, simultaneously
from fastapi.testclient import TestClient

from ticket_system.models import Category, Priority, Status, Suggestion, Ticket
from ticket_system.services import classifier
from ticket_system.store import TicketStore

Payload = dict[str, Any]
Create = Callable[..., Payload]
Stored = Callable[[], list[Payload]]

SAMPLES = {"sample_tickets.csv": 50, "sample_tickets.json": 20, "sample_tickets.xml": 30}
SIMULTANEOUS = 24
RESOLVED = {"resolved", "closed"}
CLASSIFY = {"auto_classify": "true"}

# What the rules say about the sample tickets that come without category and priority.
EXPECTED_SUGGESTIONS = {
    "Password reset link expired": ("account_access", "medium"),
    "Question about the subscription": ("billing_question", "medium"),
    "Search is not working": ("technical_issue", "medium"),
    "Export to spreadsheet": ("feature_request", "medium"),
    "Thank you": ("other", "medium"),
    "Security question about sharing": ("other", "urgent"),
}


def editable(ticket: Payload, **changes: Any) -> Payload:
    """The body of an update: the ticket without its server-owned fields."""
    owned = {"id", "created_at", "updated_at", "resolved_at", "classification"}
    return {field: value for field, value in ticket.items() if field not in owned} | changes


def time_of(ticket: Payload, field: str) -> datetime:
    return datetime.fromisoformat(ticket[field])


def import_sample(client: httpx.Client, name: str) -> int:
    response = client.post(
        "/tickets/import", params=CLASSIFY, files={"file": (name, fixture_bytes(name))}
    )
    assert failures(response) == {}
    assert response.json()["total"] == SAMPLES[name]
    return SAMPLES[name]


# Workflows


def test_complete_ticket_lifecycle(client: TestClient, payload: Payload, clock: FakeClock) -> None:
    """UF-1, then deletion."""
    text = {"subject": "Refund asap", "description": "I want a refund for the last invoice."}
    created = client.post("/tickets", params=CLASSIFY, json=payload | text)
    assert created.status_code == 201
    url = created.headers["location"]
    ticket = created.json()
    assert (ticket["category"], ticket["priority"]) == ("billing_question", "high")
    assert client.get(url).json() == ticket
    assert client.get("/tickets").json() == [ticket]

    def update(**changes: Any) -> Payload:
        clock.advance(60)
        response = client.put(url, json=editable(client.get(url).json(), **changes))
        assert response.status_code == 200, response.text
        return response.json()

    ticket = update(category="account_access", assigned_to="agent-1")
    assert ticket["classification"]["source"] == "manual"
    assert ticket["classification"]["category"] == "billing_question"
    assert client.get("/tickets", params={"assigned_to": "agent-1"}).json() == [ticket]

    assert update(status="in_progress")["resolved_at"] is None
    resolved = update(status="resolved")
    assert resolved["resolved_at"] == resolved["updated_at"]
    assert update(status="closed")["resolved_at"] == resolved["resolved_at"]
    reopened = update(status="in_progress")
    assert reopened["resolved_at"] is None
    assert reopened["classification"] == ticket["classification"]

    clock.advance(60)
    assert client.post(f"{url}/auto-classify").json()["category"] == "billing_question"
    final = client.get(url).json()
    assert (final["category"], final["classification"]["source"]) == ("billing_question", "auto")
    assert (final["id"], final["created_at"]) == (ticket["id"], created.json()["created_at"])
    assert time_of(final, "updated_at") > time_of(reopened, "updated_at")

    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.put(url, json=editable(final)).status_code == 404
    assert client.post(f"{url}/auto-classify").status_code == 404
    assert client.get("/tickets").json() == []


@pytest.mark.parametrize("name", SAMPLES)
def test_bulk_import_classifies_what_the_file_leaves_open(
    client: TestClient, stored: Stored, name: str
) -> None:
    import_sample(client, name)
    tickets = stored()
    assert len(tickets) == SAMPLES[name]
    assert all(ticket["classification"]["source"] == "auto" for ticket in tickets)
    without_values = [
        ticket for ticket in tickets if ticket["subject"].split(" (")[0] in EXPECTED_SUGGESTIONS
    ]
    assert without_values
    for ticket in without_values:
        expected = EXPECTED_SUGGESTIONS[ticket["subject"].split(" (")[0]]
        assert (ticket["category"], ticket["priority"]) == expected
        suggestion = ticket["classification"]
        assert (suggestion["category"], suggestion["priority"]) == expected


def test_supplied_values_of_an_imported_file_survive_classification(
    client: TestClient, stored: Stored
) -> None:
    supplied = {"category": "feature_request", "priority": "low"}
    rows = list(csv.DictReader(io.StringIO(fixture_bytes("sample_tickets.csv").decode())))
    content = as_csv([row | supplied for row in rows])
    response = client.post("/tickets/import", params=CLASSIFY, files={"file": ("a.csv", content)})
    assert failures(response) == {}
    tickets = stored()
    assert len(tickets) == len(rows)
    for ticket in tickets:
        assert {field: ticket[field] for field in supplied} == supplied
    # Not vacuous: for some of them the rules suggested another category and another priority.
    for field, value in supplied.items():
        assert any(ticket["classification"][field] != value for ticket in tickets)


def test_partly_valid_import_then_a_broken_file(
    client: TestClient, stored: Stored, payload: Payload
) -> None:
    """UF-2 and UF-3: 8 of 10 records are stored; a truncated file adds nothing."""
    records = [payload | {"customer_id": f"C-{number}"} for number in range(1, 11)]
    records[2]["customer_email"] = "bad"
    records[6]["description"] = "short"
    response = client.post("/tickets/import", files={"file": ("a.csv", as_csv(records))})
    assert failures(response) == {3: {"customer_email"}, 7: {"description"}}
    assert (response.json()["total"], response.json()["successful"]) == (10, 8)
    imported = stored()
    assert [ticket["customer_id"] for ticket in imported] == [
        f"C-{number}" for number in range(1, 11) if number not in (3, 7)
    ]

    broken = fixture_bytes("invalid/truncated.xml")
    assert file_problem(client.post("/tickets/import", files={"file": ("a.xml", broken)}))
    assert stored() == imported


def as_csv(records: list[Payload]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, records[0])
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue().encode()


def test_category_and_priority_filters_combine_over_imported_tickets(client: TestClient) -> None:
    """UF-4 over all 100 sample tickets: every combination gives exactly the matching tickets."""
    for name in SAMPLES:
        import_sample(client, name)
    everything = client.get("/tickets").json()
    assert len(everything) == 100
    counts = Counter((ticket["category"], ticket["priority"]) for ticket in everything)
    # Both kinds of combination occur: with matches and without.
    assert 0 < len(counts) < len(Category) * len(Priority)

    for category, priority in product(Category, Priority):
        found = client.get("/tickets", params={"category": category, "priority": priority}).json()
        assert found == [
            ticket
            for ticket in everything
            if (ticket["category"], ticket["priority"]) == (category, priority)
        ]


def test_a_changed_ticket_moves_between_combined_filters(
    client: TestClient, create: Create
) -> None:
    before = {"category": "billing_question", "priority": "urgent"}
    after = {"category": "billing_question", "priority": "low"}
    ticket = create(**before)
    other = create(**after)
    changed = client.put(f"/tickets/{ticket['id']}", json=editable(ticket, **after)).json()
    assert client.get("/tickets", params=before).json() == []
    assert client.get("/tickets", params=after).json() == [other, changed]


# Requests that overlap


@pytest.fixture
def slow_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """A delay between reading and writing, so that a missing lock shows itself every time."""
    read = TicketStore.get

    def slow_get(store: TicketStore, ticket_id: Any) -> Ticket:
        ticket = read(store, ticket_id)
        time.sleep(0.005)
        return ticket

    monkeypatch.setattr(TicketStore, "get", slow_get)


def test_simultaneous_creations_give_unique_tickets(http: httpx.Client, payload: Payload) -> None:
    statuses = list(Status)
    bodies = [
        payload | {"customer_id": f"C-{number}", "status": statuses[number % len(statuses)]}
        for number in range(SIMULTANEOUS)
    ]
    responses = simultaneously([partial(http.post, "/tickets", json=body) for body in bodies])
    assert {response.status_code for response in responses} == {201}
    created = [response.json() for response in responses]
    assert len({ticket["id"] for ticket in created}) == SIMULTANEOUS
    assert [ticket["customer_id"] for ticket in created] == [body["customer_id"] for body in bodies]
    listed = {ticket["id"]: ticket for ticket in http.get("/tickets").json()}
    assert listed == {ticket["id"]: ticket for ticket in created}
    for ticket in created:
        assert (ticket["resolved_at"] is not None) == (ticket["status"] in RESOLVED)


@pytest.mark.usefixtures("slow_store")
def test_simultaneous_updates_leave_exactly_one_submitted_version(
    http: httpx.Client, payload: Payload
) -> None:
    """FR-3.7. The clock stands still, so every update adds exactly 1 µs to the time of the
    version it replaces: a lost one would be missing from the sum."""
    ticket = http.post("/tickets", json=payload).json()
    url = f"/tickets/{ticket['id']}"
    statuses = list(Status)
    # Each field tells the version, so a mixture of two would be noticed.
    bodies = [
        editable(
            ticket,
            customer_name=f"Name {number}",
            subject=f"Subject {number}",
            description=f"Description {number}",
            tags=[f"tag-{number}"],
            status=statuses[number % len(statuses)],
        )
        for number in range(SIMULTANEOUS)
    ]
    responses = simultaneously([partial(http.put, url, json=body) for body in bodies])
    assert {response.status_code for response in responses} == {200}

    final = http.get(url).json()
    assert editable(final) in bodies
    assert (final["resolved_at"] is not None) == (final["status"] in RESOLVED)
    start = time_of(ticket, "updated_at")
    times = sorted(time_of(response.json(), "updated_at") for response in responses)
    assert times == [start + timedelta(microseconds=n) for n in range(1, SIMULTANEOUS + 1)]
    # The last write wins.
    assert time_of(final, "updated_at") == times[-1]
    last = max((response.json() for response in responses), key=lambda t: t["updated_at"])
    assert final == last


def test_simultaneous_classifications_and_updates_never_mix_texts(
    http: httpx.Client, payload: Payload, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stored suggestion in force belongs to the text it is stored with (§4.2)."""

    def slow_classify(subject: str, description: str) -> Suggestion:
        suggestion = classifier.classify(subject, description)
        time.sleep(0.005)
        return suggestion

    monkeypatch.setattr("ticket_system.services.tickets.classify", slow_classify)
    manual = {"category": "other", "priority": "low"}
    ticket = http.post("/tickets", json=payload | manual).json()
    url = f"/tickets/{ticket['id']}"
    texts = ["A critical login problem", "Refund this invoice asap"]
    bodies = [editable(ticket, description=text, **manual) for text in texts]
    rounds = 5

    def update_repeatedly(first: int) -> list[Payload]:
        answers = [http.put(url, json=bodies[(first + n) % 2]) for n in range(rounds)]
        assert {answer.status_code for answer in answers} == {200}
        return [answer.json() for answer in answers]

    def classify_repeatedly() -> list[Payload]:
        seen = []
        for _ in range(rounds):
            assert http.post(f"{url}/auto-classify").status_code == 200
            seen.append(http.get(url).json())
        return seen

    pairs = [(partial(update_repeatedly, n), classify_repeatedly) for n in range(SIMULTANEOUS // 2)]
    results = simultaneously([call for pair in pairs for call in pair])
    final = http.get(url).json()
    snapshots = [*(seen for result in results for seen in result), final]
    for seen in snapshots:
        values = {field: seen[field] for field in manual}
        suggestion = seen["classification"]
        if suggestion is None or suggestion["source"] == "manual":
            assert values == manual
        else:
            expected = classifier.classify(seen["subject"], seen["description"])
            assert values == {"category": expected.category, "priority": expected.priority}
            assert values == {field: suggestion[field] for field in manual}
    # Not vacuous: both kinds of state were seen.
    assert {(seen["classification"] or {}).get("source") for seen in snapshots} >= {
        "auto",
        "manual",
    }
    # Every one of them was applied: the clock stands still, so each adds 1 µs.
    passed = time_of(final, "updated_at") - time_of(ticket, "updated_at")
    assert passed == timedelta(microseconds=SIMULTANEOUS * rounds)


@pytest.mark.usefixtures("slow_store")
def test_simultaneous_deletions_succeed_once(http: httpx.Client, payload: Payload) -> None:
    url = f"/tickets/{http.post('/tickets', json=payload).json()['id']}"
    responses = simultaneously([partial(http.delete, url)] * SIMULTANEOUS)
    statuses = Counter(response.status_code for response in responses)
    assert statuses == {204: 1, 404: SIMULTANEOUS - 1}
    assert http.get("/tickets").json() == []


def test_a_reader_sees_an_import_as_a_whole_or_not_at_all(
    http: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    write = TicketStore.add_many

    def slow_write(store: TicketStore, tickets: Iterable[Ticket]) -> None:
        # Storing the tickets one by one would give the readers time to see a part of them.
        time.sleep(0.002)
        write(store, tickets)

    monkeypatch.setattr(TicketStore, "add_many", slow_write)
    name = "sample_tickets.csv"
    imports = 4
    imported = Event()

    def import_all() -> list[int]:
        try:
            return [import_sample(http, name) for _ in range(imports)]
        finally:
            imported.set()

    def read_until_imported() -> list[int]:
        counts = []
        while not imported.is_set():
            counts.append(len(http.get("/tickets").json()))
        return counts

    _, *reads = simultaneously([import_all, *[read_until_imported] * SIMULTANEOUS])
    counts = {count for read in reads for count in read}
    assert counts <= {number * SAMPLES[name] for number in range(imports + 1)}
    # Not vacuous: some of the reads came between the imports.
    assert counts - {0, imports * SAMPLES[name]}
    assert len(http.get("/tickets").json()) == imports * SAMPLES[name]
