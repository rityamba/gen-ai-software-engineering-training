"""Classification (FR-1.6, FR-6.7, FR-7)."""

import json
import logging
import os
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from threading import Event
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from conftest import FakeClock
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ticket_system.app import create_app
from ticket_system.config import Config
from ticket_system.models import Suggestion, TicketUpdate
from ticket_system.services import classifier
from ticket_system.services.keywords import (
    CATEGORY_KEYWORDS,
    PRIORITY_KEYWORDS,
    REPRODUCTION_SIGNS,
)
from ticket_system.services.tickets import TicketService

Payload = dict[str, Any]
Create = Callable[..., Payload]

# A copy of technical plan §7.1, written out so that a lost or changed keyword is noticed.
CATEGORIES = {
    "account_access": """
        login: log in, logging in, sign in
        password: passwords
        2fa: two-factor, two factor
        locked out: account locked
        account access: access my account""",
    "billing_question": """
        payment: payments, paid
        invoice: invoices
        refund: refunds, refunded
        charge: charges, charged
        billing: bill, billed
        subscription: subscriptions""",
    "technical_issue": """
        error: errors
        crash: crashes, crashed, crashing
        bug: bugs
        defect: defects
        not working: doesn't work, does not work, stopped working
        broken:
        timeout: timeouts, timed out
        freeze: freezes, frozen""",
    "feature_request": """
        feature request: new feature
        enhancement: enhancements
        suggestion: suggestions, suggest
        please add: add support for
        would be nice: would be great""",
}
SIGNS = """
    steps to reproduce: reproduction steps, how to reproduce
    expected result: expected behavior, expected behaviour
    actual result: actual behavior, actual behaviour
    reproducible: can be reproduced"""
PRIORITIES = {
    "urgent": """
        can't access: cannot access, can not access
        critical:
        production down:
        security:""",
    "high": """
        important:
        blocking:
        asap:""",
    "low": """
        minor:
        cosmetic:
        suggestion: suggestions""",
}


def rules(text: str) -> dict[str, tuple[str, ...]]:
    pairs = (line.strip().split(":") for line in text.strip().splitlines())
    return {
        key: tuple(variant.strip() for variant in variants.split(",") if variant.strip())
        for key, variants in pairs
    }


def every_variant(groups: dict[str, str]) -> list[tuple[str, str, str]]:
    return [
        (group, key, variant)
        for group, text in groups.items()
        for key, variants in rules(text).items()
        for variant in (key, *variants)
    ]


def classify(text: str, subject: str = "Hello") -> Suggestion:
    return classifier.classify(subject, text)


def test_keyword_rules_are_those_of_the_plan() -> None:
    assert {str(name): keys for name, keys in CATEGORY_KEYWORDS.items()} == {
        name: rules(text) for name, text in CATEGORIES.items()
    }
    assert rules(SIGNS) == REPRODUCTION_SIGNS
    assert {str(name): keys for name, keys in PRIORITY_KEYWORDS.items()} == {
        name: rules(text) for name, text in PRIORITIES.items()
    }


# Category and priority rules


@pytest.mark.parametrize(("category", "key", "variant"), every_variant(CATEGORIES))
def test_every_category_keyword(category: str, key: str, variant: str) -> None:
    result = classify(f"We saw {variant.upper()}, again")
    assert result.category == category
    assert result.keywords_found == (key,)
    assert result.confidence == 0.5


@pytest.mark.parametrize(("priority", "key", "variant"), every_variant(PRIORITIES))
def test_every_priority_keyword(priority: str, key: str, variant: str) -> None:
    result = classify(f"({variant.title()})")
    assert result.priority == priority
    assert result.keywords_found == (key,)


def test_the_wording_of_the_assignment_is_a_bug_report() -> None:
    """TASKS.md: "bug_report - defects with reproduction steps"."""
    result = classify(
        "Steps to reproduce: press Export. Expected result: a file", "Defect in export"
    )
    assert result.category == "bug_report"
    assert result.keywords_found == ("defect", "steps to reproduce", "expected result")
    assert "Category bug_report: matched" in result.reasoning


@pytest.mark.parametrize(("_", "key", "variant"), every_variant({"": SIGNS}))
def test_a_defect_with_any_reproduction_sign_is_a_bug_report(
    _: str, key: str, variant: str
) -> None:
    result = classify(f"A crash. {variant}: press Save")
    assert result.category == "bug_report"
    assert result.keywords_found == ("crash", key)
    assert result.confidence == 0.65


def test_nothing_found_is_other_and_medium_without_confidence() -> None:
    assert classify("The printer stays silent").model_dump() == {
        "category": "other",
        "priority": "medium",
        "confidence": 0,
        "reasoning": "Category other: no keywords found. Priority medium: no keywords found.",
        "keywords_found": (),
    }


def test_a_defect_without_reproduction_signs_is_a_technical_issue() -> None:
    assert classify("The app has a bug").category == "technical_issue"


def test_reproduction_signs_without_a_defect_are_reported_but_are_no_evidence() -> None:
    result = classify("Steps to reproduce: press Save")
    assert (result.category, result.confidence) == ("other", 0)
    assert result.keywords_found == ("steps to reproduce",)


def test_everyday_use_of_expected_and_actual_is_not_a_bug_report() -> None:
    result = classify("I expected a refund, the actual amount is wrong")
    assert (result.category, result.confidence) == ("billing_question", 0.5)


def test_the_category_with_most_keys_wins() -> None:
    result = classify("An error after the payment of the invoice")
    assert (result.category, result.confidence) == ("billing_question", 0.43)
    assert result.keywords_found == ("payment", "invoice", "error")


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("login payment crash suggestion", "account_access"),
        ("suggestion crash payment", "billing_question"),
        ("suggestion enhancement crash reproducible", "bug_report"),
        ("payment refund crash reproducible", "billing_question"),
        ("suggestion crash", "technical_issue"),
    ],
)
def test_a_tie_goes_to_the_first_category_of_the_order(text: str, category: str) -> None:
    assert classify(text).category == category


@pytest.mark.parametrize(
    ("text", "priority"),
    [
        ("minor but important and critical", "urgent"),
        ("cosmetic, yet blocking", "high"),
        ("asap", "high"),
        ("a minor thing", "low"),
        ("anything else", "medium"),
    ],
)
def test_the_highest_priority_wins(text: str, priority: str) -> None:
    assert classify(text).priority == priority


@pytest.mark.parametrize(
    "text",
    [
        "insecurity unimportant minority debugged billboard",
        "critically terror criticals",
        "security_team 2security bug1 éerror",
        "can't accessorise",
    ],
)
def test_parts_of_words_do_not_match(text: str) -> None:
    assert classify(text).keywords_found == ()


@pytest.mark.parametrize(
    "text", ["security-related", "non-security", "'security'", "security!", "security"]
)
def test_punctuation_and_hyphens_are_word_boundaries(text: str) -> None:
    assert classify(text).keywords_found == ("security",)


@pytest.mark.parametrize("apostrophe", ["'", *map(chr, (0x2018, 0x2019, 0x02BC))])
def test_apostrophes_are_equal(apostrophe: str) -> None:
    result = classify(f"I CAN{apostrophe}T ACCESS it, it doesn{apostrophe}t work")
    assert result.keywords_found == ("not working", "can't access")


def test_a_phrase_can_span_any_whitespace() -> None:
    assert classify(f"production \n\t{chr(0xA0)} down").priority == "urgent"


def test_both_fields_are_examined_but_a_phrase_does_not_span_them() -> None:
    result = classify("the password", subject="Login")
    assert result.keywords_found == ("login", "password")
    assert classify("down again", subject="Production").priority == "medium"


# Confidence and reporting


@pytest.mark.parametrize(
    ("text", "confidence"),
    [
        ("login", 0.5),
        ("login log in sign in LOGIN", 0.5),
        ("login password", 0.65),
        ("login password 2fa", 0.8),
        ("login password 2fa locked out", 0.95),
        ("login password 2fa locked out account access", 0.95),
        ("login payment", 0.25),
        ("login password payment", 0.43),
        ("crash bug reproducible payment", 0.6),
    ],
)
def test_confidence_grows_with_evidence_and_falls_with_conflicts(
    text: str, confidence: float
) -> None:
    assert classify(text).confidence == confidence


def test_every_key_is_reported_once_in_the_order_of_the_rules() -> None:
    texts = [*CATEGORIES.values(), SIGNS, *PRIORITIES.values()]
    keys = [key for text in texts for key in rules(text)]
    result = classify(" . ".join(reversed(keys)))
    assert result.keywords_found == tuple(dict.fromkeys(keys))
    assert keys.count("suggestion") == 2
    assert 0 < result.confidence <= 1


def test_reasoning_names_the_keys_of_the_category_and_the_priority() -> None:
    result = classify("Login fails, the passwords too. I can't access it. A minor error")
    assert result.reasoning == (
        'Category account_access: matched "login", "password". '
        'Priority urgent: matched "can\'t access".'
    )


# Endpoint


def test_classify_applies_and_stores_the_result(
    client: TestClient, create: Create, clock: FakeClock
) -> None:
    ticket = create(subject="Login", description="My password is wrong, I can't access it")
    clock.advance(5)
    response = client.post(f"/tickets/{ticket['id']}/auto-classify")
    assert response.status_code == 200
    result = {
        "category": "account_access",
        "priority": "urgent",
        "confidence": 0.65,
        "reasoning": 'Category account_access: matched "login", "password". '
        'Priority urgent: matched "can\'t access".',
        "keywords_found": ["login", "password", "can't access"],
    }
    assert response.json() == result
    assert client.get(f"/tickets/{ticket['id']}").json() == ticket | {
        "category": "account_access",
        "priority": "urgent",
        "updated_at": "2026-01-01T12:00:05Z",
        "classification": result
        | {"source": "auto", "classified_at": "2026-01-01T12:00:05Z", "overridden_at": None},
    }


def test_classify_increases_updated_at_even_if_the_clock_does_not(
    client: TestClient, create: Create
) -> None:
    ticket = create()
    url = f"/tickets/{ticket['id']}"
    times = [ticket["updated_at"]]
    for _ in range(2):
        client.post(f"{url}/auto-classify")
        times.append(client.get(url).json()["updated_at"])
    assert len(set(times)) == 3
    assert times[2] == client.get(url).json()["classification"]["classified_at"]


@pytest.mark.parametrize("ticket_id", [str(uuid4()), "not-a-uuid"])
def test_classify_an_unknown_ticket(client: TestClient, ticket_id: str) -> None:
    response = client.post(f"/tickets/{ticket_id}/auto-classify")
    assert (response.status_code, response.json()) == (404, {"error": "Ticket not found"})


def test_a_simultaneous_update_waits_until_the_classification_is_stored(
    app: FastAPI,
    client: TestClient,
    create: Create,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Otherwise the stored result could belong to a text that has been replaced (§4.2)."""
    ticket = create(**URGENT_LOGIN)
    ticket_id = UUID(ticket["id"])
    data = TicketUpdate.model_validate(editable(ticket, subject="Refund", description="An invoice"))
    service: TicketService = app.state.tickets
    started, release = Event(), Event()

    def slow_classify(subject: str, description: str) -> Suggestion:
        started.set()
        assert release.wait(10)
        return classifier.classify(subject, description)

    monkeypatch.setattr("ticket_system.services.tickets.classify", slow_classify)
    with ThreadPoolExecutor() as pool:
        try:
            classifying = pool.submit(service.classify, ticket_id)
            assert started.wait(10)
            updating = pool.submit(service.update, ticket_id, data)
            # An update that does not wait finishes well within this time.
            assert wait([updating], timeout=0.3).not_done
        finally:
            release.set()
    assert classifying.result().category == "account_access"
    stored = updating.result()
    assert stored.subject == "Refund"
    # The update came after the classification, so it overrides the values it had applied.
    assert stored.classification is not None
    assert stored.classification.source == "manual"
    assert stored.classification.classified_at < stored.updated_at


# On creation and import

URGENT_LOGIN = {"subject": "Login", "description": "A critical login problem"}


@pytest.mark.parametrize("query", ["", "?auto_classify=false"])
def test_creation_does_not_classify_unless_asked(
    client: TestClient, payload: Payload, query: str
) -> None:
    body = client.post(f"/tickets{query}", json=payload | URGENT_LOGIN).json()
    assert (body["category"], body["priority"]) == ("other", "medium")
    assert body["classification"] is None


def test_creation_classifies_when_asked(client: TestClient, payload: Payload) -> None:
    response = client.post("/tickets?auto_classify=true", json=payload | URGENT_LOGIN)
    assert response.status_code == 201
    body = response.json()
    assert (body["category"], body["priority"]) == ("account_access", "urgent")
    classification = body["classification"]
    assert (classification["source"], classification["confidence"]) == ("auto", 0.5)
    assert classification["classified_at"] == body["created_at"] == body["updated_at"]
    assert client.get(f"/tickets/{body['id']}").json() == body


@pytest.mark.parametrize(
    ("supplied", "in_force"),
    [
        ({"category": "other"}, ("other", "urgent")),
        ({"priority": "medium"}, ("account_access", "medium")),
        ({"category": "billing_question", "priority": "low"}, ("billing_question", "low")),
    ],
)
def test_supplied_values_survive_and_the_suggestion_is_kept(
    client: TestClient, payload: Payload, supplied: Payload, in_force: tuple[str, str]
) -> None:
    body = client.post("/tickets?auto_classify=true", json=payload | URGENT_LOGIN | supplied).json()
    assert (body["category"], body["priority"]) == in_force
    classification = body["classification"]
    assert (classification["category"], classification["priority"]) == ("account_access", "urgent")
    assert (classification["source"], classification["overridden_at"]) == ("auto", None)


HEADER = "customer_id,customer_email,customer_name,subject,description,category,priority\n"
START_OF_ROW = "C-1,jo@example.com,Jo,Login,A critical login problem,"

IMPORTS = {
    "a.csv": f"{HEADER}{START_OF_ROW},\n{START_OF_ROW}other,medium\n{START_OF_ROW},wrong\n",
    "a.json": json.dumps(
        [
            {
                "customer_id": "C-1",
                "customer_email": "jo@example.com",
                "customer_name": "Jo",
                **URGENT_LOGIN,
                **extra,
            }
            for extra in ({}, {"category": "other", "priority": "medium"}, {"priority": "wrong"})
        ]
    ),
    "a.xml": "<tickets>"
    + "".join(
        "<ticket><customer_id>C-1</customer_id><customer_email>jo@example.com</customer_email>"
        "<customer_name>Jo</customer_name><subject>Login</subject>"
        f"<description>A critical login problem</description>{extra}</ticket>"
        for extra in (
            "<category/>",
            "<category>other</category><priority>medium</priority>",
            "<priority>wrong</priority>",
        )
    )
    + "</tickets>",
}


@pytest.mark.parametrize("name", IMPORTS)
def test_import_classifies_when_asked_and_keeps_supplied_values(
    client: TestClient, name: str
) -> None:
    url = "/tickets/import?auto_classify=true"
    summary = client.post(url, files={"file": (name, IMPORTS[name])}).json()
    assert (summary["successful"], summary["failed"]) == (2, 1)
    supplied, classified = client.get("/tickets").json()
    assert (classified["category"], classified["priority"]) == ("account_access", "urgent")
    assert (supplied["category"], supplied["priority"]) == ("other", "medium")
    for ticket in (supplied, classified):
        assert ticket["classification"]["category"] == "account_access"
        assert ticket["classification"]["classified_at"] == ticket["created_at"]


def test_import_does_not_classify_unless_asked(client: TestClient) -> None:
    client.post("/tickets/import", files={"file": ("a.csv", IMPORTS["a.csv"])})
    assert [ticket["classification"] for ticket in client.get("/tickets").json()] == [None, None]


@pytest.mark.parametrize(
    ("query", "fields"),
    [
        ("auto_classify=maybe", {"auto_classify"}),
        ("auto_classify=", {"auto_classify"}),
        ("autoclassify=true", {"autoclassify"}),
        ("auto_classify=true&auto_classify=true", {"auto_classify"}),
        ("auto_classify=true&auto_classify=true&typo=1", {"auto_classify", "typo"}),
    ],
)
@pytest.mark.parametrize("path", ["/tickets", "/tickets/import"])
def test_creation_and_import_have_a_strict_query(
    client: TestClient, payload: Payload, path: str, query: str, fields: set[str]
) -> None:
    files = {"file": ("a.csv", IMPORTS["a.csv"])}
    sent: Payload = {"files": files} if "import" in path else {"json": payload}
    response = client.post(f"{path}?{query}", **sent)
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "Validation failed"
    assert {detail["field"] for detail in body["details"]} == fields
    assert client.get("/tickets").json() == []


def test_an_invalid_flag_is_reported_with_the_problems_of_the_body(
    client: TestClient, payload: Payload
) -> None:
    response = client.post("/tickets?auto_classify=maybe", json=payload | {"subject": ""})
    assert {detail["field"] for detail in response.json()["details"]} == {
        "auto_classify",
        "subject",
    }
    assert "maybe" not in response.text


# Manual override


def editable(ticket: Payload, **changes: Any) -> Payload:
    owned = ("id", "created_at", "updated_at", "resolved_at", "classification")
    return {key: value for key, value in ticket.items() if key not in owned} | changes


@pytest.fixture
def classified(client: TestClient, payload: Payload, clock: FakeClock) -> Payload:
    """Classified as account_access and urgent; the clock has moved since."""
    ticket = client.post("/tickets?auto_classify=true", json=payload | URGENT_LOGIN).json()
    clock.advance(5)
    return ticket


@pytest.mark.parametrize("change", [{"category": "other"}, {"priority": "low"}])
def test_override_keeps_the_suggestion_and_marks_it_manual(
    client: TestClient, classified: Payload, change: Payload
) -> None:
    body = client.put(f"/tickets/{classified['id']}", json=editable(classified, **change)).json()
    assert change.items() <= body.items()
    assert body["classification"] == classified["classification"] | {
        "source": "manual",
        "overridden_at": body["updated_at"],
    }


def test_unchanged_values_are_no_override_and_edited_text_is_not_reclassified(
    client: TestClient, classified: Payload
) -> None:
    new_text = {"subject": "Refund", "description": "A minor invoice suggestion"}
    body = client.put(f"/tickets/{classified['id']}", json=editable(classified, **new_text)).json()
    assert body["subject"] == "Refund"
    for field in ("category", "priority", "classification"):
        assert body[field] == classified[field]


def test_an_update_without_an_override_leaves_an_unclassified_ticket_unclassified(
    client: TestClient, create: Create
) -> None:
    ticket = create()
    body = client.put(f"/tickets/{ticket['id']}", json=editable(ticket, status="closed")).json()
    assert body["classification"] is None


def test_override_is_judged_by_the_values_in_force_and_not_by_the_suggestion(
    client: TestClient, payload: Payload
) -> None:
    ticket = client.post(
        "/tickets?auto_classify=true", json=payload | URGENT_LOGIN | {"category": "other"}
    ).json()
    url = f"/tickets/{ticket['id']}"
    kept = client.put(url, json=editable(ticket)).json()
    assert kept["classification"] == ticket["classification"]
    changed = client.put(url, json=editable(ticket, category="account_access")).json()
    assert changed["classification"]["source"] == "manual"


def test_an_override_stays_until_the_next_change_moves_its_time(
    client: TestClient, classified: Payload, clock: FakeClock
) -> None:
    url = f"/tickets/{classified['id']}"
    first = client.put(url, json=editable(classified, priority="low")).json()
    clock.advance(5)
    unchanged = client.put(url, json=editable(first, tags=["vip"])).json()
    assert unchanged["classification"] == first["classification"]
    second = client.put(url, json=editable(first, priority="high")).json()
    assert second["classification"] == first["classification"] | {
        "overridden_at": second["updated_at"]
    }


def test_manual_values_of_an_unclassified_ticket(client: TestClient, create: Create) -> None:
    ticket = create()
    url = f"/tickets/{ticket['id']}"
    manual = client.put(url, json=editable(ticket, priority="high")).json()
    assert manual["classification"] == {
        "category": None,
        "priority": None,
        "confidence": 0,
        "reasoning": "Set manually",
        "keywords_found": [],
        "source": "manual",
        "classified_at": None,
        "overridden_at": manual["updated_at"],
    }


def test_explicit_classification_replaces_an_override(
    client: TestClient, classified: Payload
) -> None:
    url = f"/tickets/{classified['id']}"
    client.put(
        url,
        json=editable(classified, category="other", subject="Refund", description="Invoice, asap"),
    )
    client.post(f"{url}/auto-classify")
    body = client.get(url).json()
    assert (body["category"], body["priority"]) == ("billing_question", "high")
    classification = body["classification"]
    assert (classification["category"], classification["source"]) == ("billing_question", "auto")
    assert classification["overridden_at"] is None
    assert classification["classified_at"] == body["updated_at"]


def test_a_client_cannot_send_a_classification(client: TestClient, classified: Payload) -> None:
    for changed in ({"classification": None}, {"classification": classified["classification"]}):
        response = client.put(f"/tickets/{classified['id']}", json=editable(classified) | changed)
        assert response.json()["details"][0]["field"] == "classification"


# Decision log

PRIVATE = {
    "customer_id": "secret-id",
    "customer_email": "secret@example.com",
    "customer_name": "Secret Name",
    "subject": "secret login",
    "description": "secret critical description",
    "assigned_to": "secret-agent",
    "tags": ["secret-tag"],
}


@pytest.fixture
def decisions(caplog: pytest.LogCaptureFixture) -> Callable[[], list[str]]:
    def messages() -> list[str]:
        return [
            record.getMessage()
            for record in caplog.records
            if record.name == "ticket_system.decisions"
        ]

    return messages


def test_every_decision_is_logged_once_without_customer_data(
    client: TestClient, payload: Payload, decisions: Callable[[], list[str]]
) -> None:
    plain = client.post("/tickets", json=payload | PRIVATE).json()
    assert decisions() == []
    ticket = client.post("/tickets?auto_classify=true", json=payload | PRIVATE).json()
    url = f"/tickets/{ticket['id']}"
    client.put(url, json=editable(ticket, status="in_progress"))
    client.put(url, json=editable(ticket, priority="low"))
    client.post(f"{url}/auto-classify")
    client.put(f"/tickets/{plain['id']}", json=editable(plain, category="bug_report"))
    suggested = (
        "suggested_category=account_access suggested_priority=urgent "
        'confidence=0.50 keywords=["login", "critical"]'
    )
    assert decisions() == [
        f"ticket={ticket['id']} source=auto category=account_access priority=urgent {suggested}",
        f"ticket={ticket['id']} source=manual category=account_access priority=low {suggested}",
        f"ticket={ticket['id']} source=auto category=account_access priority=urgent {suggested}",
        f"ticket={plain['id']} source=manual category=bug_report priority=medium "
        "suggested_category=none suggested_priority=none confidence=0.00 keywords=[]",
    ]
    assert "secret" not in "".join(decisions()).lower()


def test_failed_operations_decide_nothing(
    client: TestClient, classified: Payload, decisions: Callable[[], list[str]]
) -> None:
    before = decisions()
    client.put(f"/tickets/{classified['id']}", json=editable(classified, priority="soon"))
    client.put(f"/tickets/{uuid4()}", json=editable(classified, priority="low"))
    client.post(f"/tickets/{uuid4()}/auto-classify")
    assert decisions() == before


def test_imported_decisions_are_logged_with_the_values_in_force(
    client: TestClient, decisions: Callable[[], list[str]]
) -> None:
    url = "/tickets/import?auto_classify=true"
    client.post(url, files={"file": ("a.csv", IMPORTS["a.csv"])})
    assert [line.split()[2:6] for line in decisions()] == [
        [
            "category=account_access",
            "priority=urgent",
            "suggested_category=account_access",
            "suggested_priority=urgent",
        ],
        [
            "category=other",
            "priority=medium",
            "suggested_category=account_access",
            "suggested_priority=urgent",
        ],
    ]


def test_decisions_are_logged_whatever_the_level() -> None:
    create_app(Config(log_level="ERROR"))
    try:
        assert logging.getLogger("ticket_system.decisions").isEnabledFor(logging.INFO)
        assert not logging.getLogger("ticket_system.other").isEnabledFor(logging.INFO)
    finally:
        create_app(Config())


@pytest.fixture
def service(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    """A separately started service: its address and its log."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    log = tmp_path / "service.log"
    command = [sys.executable, "-m", "uvicorn", "ticket_system.app:create_app", "--factory"]
    with log.open("w") as output:
        process = subprocess.Popen(
            [*command, "--port", str(port)],
            stdout=output,
            stderr=output,
            env=os.environ | {"LOG_LEVEL": "ERROR"},
        )
        try:
            url = f"http://127.0.0.1:{port}"
            wait_until_healthy(url, process, log)
            yield url, log
        finally:
            process.terminate()
            process.wait(timeout=10)


def wait_until_healthy(url: str, process: subprocess.Popen[bytes], log: Path) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline and process.poll() is None:
        try:
            httpx.get(f"{url}/health").raise_for_status()
            return
        except httpx.TransportError:
            time.sleep(0.05)
    pytest.fail(f"The service did not start: {log.read_text()}")


def test_a_separate_service_logs_every_decision_without_customer_data(
    service: tuple[str, Path], payload: Payload
) -> None:
    url, log = service
    tickets = f"{url}/tickets"
    flag = {"auto_classify": "true"}
    ticket = httpx.post(tickets, params=flag, json=payload | PRIVATE).json()
    one = f"{tickets}/{ticket['id']}"
    httpx.put(one, json=editable(ticket, priority="low"))
    httpx.post(f"{one}/auto-classify")
    httpx.post(f"{tickets}/import", params=flag, files={"file": ("a.csv", IMPORTS["a.csv"])})
    text = log.read_text()
    lines = [line for line in text.splitlines() if " INFO ticket_system.decisions " in line]
    sources = [line.split("source=")[1].split()[0] for line in lines]
    assert sources == ["auto", "manual", "auto", "auto", "auto"]
    for private in ("secret", "jo@example.com", "login problem"):
        assert private not in text.lower()
