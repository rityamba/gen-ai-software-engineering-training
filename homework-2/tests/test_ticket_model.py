"""Validation rules, defaults and immutability of the models (FR-1.4, FR-5)."""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from ticket_system.models import MAX_FIELDS, MAX_TAGS, Metadata, Ticket, TicketCreate, TicketUpdate

Payload = dict[str, Any]

SERVER_OWNED = {"id", "created_at", "updated_at", "resolved_at", "classification"}


def invalid_fields(model: type[BaseModel], data: Payload) -> set[str]:
    with pytest.raises(ValidationError) as caught:
        model.model_validate(data)
    return {".".join(str(part) for part in error["loc"]) for error in caught.value.errors()}


def test_defaults(payload: Payload) -> None:
    ticket = TicketCreate.model_validate(payload)
    assert ticket.model_dump(include={"category", "priority", "status"}) == {
        "category": "other",
        "priority": "medium",
        "status": "new",
    }
    assert ticket.assigned_to is None
    assert ticket.tags == ()
    assert ticket.metadata == Metadata(source="api", browser=None, device_type=None)


def test_partial_metadata_gets_the_default_source(payload: Payload) -> None:
    ticket = TicketCreate.model_validate(payload | {"metadata": {"browser": "Firefox"}})
    assert ticket.metadata == Metadata(source="api", browser="Firefox")


@pytest.mark.parametrize(
    "field", ["customer_id", "customer_email", "customer_name", "subject", "description"]
)
def test_required_fields(payload: Payload, field: str) -> None:
    del payload[field]
    assert invalid_fields(TicketCreate, payload) == {field}


@pytest.mark.parametrize("field", ["category", "priority", "status"])
def test_update_also_requires_category_priority_and_status(
    update_payload: Payload, field: str
) -> None:
    TicketUpdate.model_validate(update_payload)
    del update_payload[field]
    assert invalid_fields(TicketUpdate, update_payload) == {field}


@pytest.mark.parametrize(
    ("field", "length"),
    [("subject", 1), ("subject", 200), ("description", 10), ("description", 2000)],
)
def test_length_at_the_limit_is_valid(payload: Payload, field: str, length: int) -> None:
    ticket = TicketCreate.model_validate(payload | {field: "x" * length})
    assert len(getattr(ticket, field)) == length


@pytest.mark.parametrize(
    ("field", "length"),
    [("subject", 0), ("subject", 201), ("description", 9), ("description", 2001)],
)
def test_length_beyond_the_limit_is_invalid(payload: Payload, field: str, length: int) -> None:
    assert invalid_fields(TicketCreate, payload | {field: "x" * length}) == {field}


def test_length_is_counted_after_trimming(payload: Payload) -> None:
    padded = payload | {"subject": f" {'s' * 200}\n", "description": f"\t{'d' * 2000} "}
    ticket = TicketCreate.model_validate(padded)
    assert ticket.subject == "s" * 200
    assert ticket.description == "d" * 2000
    assert invalid_fields(TicketCreate, payload | {"description": f"   {'d' * 9}   "}) == {
        "description"
    }


@pytest.mark.parametrize(
    "email",
    ["jo@example.com", "Jo.Smith+tag@Mail.EXAMPLE.com", "jo@bücher.de", "o'neil@example.co.uk"],
)
def test_valid_email_is_kept_as_sent(payload: Payload, email: str) -> None:
    ticket = TicketCreate.model_validate(payload | {"customer_email": email})
    assert ticket.customer_email == email


@pytest.mark.parametrize(
    "email",
    [
        "",
        "jo",
        "jo@",
        "@example.com",
        "jo@localhost",
        "jo smith@example.com",
        "jo@example.com, al@example.com",
        "Jo <jo@example.com>",
        "<jo@example.com>",
        "jo@example.test",
        "jo@corp.local",
        "a" * 250 + "@example.com",
    ],
)
def test_invalid_email(payload: Payload, email: str) -> None:
    assert invalid_fields(TicketCreate, payload | {"customer_email": email}) == {"customer_email"}


def test_email_message_does_not_repeat_the_input(payload: Payload) -> None:
    with pytest.raises(ValidationError) as caught:
        TicketCreate.model_validate(payload | {"customer_email": "se!cret@exa$mple.com"})
    assert [error["msg"] for error in caught.value.errors()] == ["Must be a valid email address"]


@pytest.mark.parametrize(
    ("field", "values"),
    [
        (
            "category",
            "account_access technical_issue billing_question feature_request bug_report other",
        ),
        ("priority", "urgent high medium low"),
        ("status", "new in_progress waiting_customer resolved closed"),
        ("metadata.source", "web_form email api chat phone"),
        ("metadata.device_type", "desktop mobile tablet"),
    ],
)
def test_enums_accept_only_the_values_of_the_specification(
    payload: Payload, field: str, values: str
) -> None:
    def with_value(value: Any) -> Payload:
        parent, _, child = field.partition(".")
        return payload | {parent: {child: value} if child else value}

    for value in values.split():
        TicketCreate.model_validate(with_value(value))
    for value in ("unknown", "", values.split()[0].upper(), 1):
        assert invalid_fields(TicketCreate, with_value(value)) == {field}


@pytest.mark.parametrize("field", ["customer_id", "customer_name", "assigned_to"])
@pytest.mark.parametrize("blank", ["", "  \n"])
def test_text_must_not_be_blank(payload: Payload, field: str, blank: str) -> None:
    assert invalid_fields(TicketCreate, payload | {field: blank}) == {field}


@pytest.mark.parametrize("blank", ["", "  \n"])
def test_tags_and_browser_must_not_be_blank(payload: Payload, blank: str) -> None:
    data = payload | {"tags": ["vip", blank], "metadata": {"browser": blank}}
    assert invalid_fields(TicketCreate, data) == {"tags.1", "metadata.browser"}


def test_optional_text_is_trimmed(payload: Payload) -> None:
    data = payload | {"assigned_to": " al ", "tags": [" vip "], "metadata": {"browser": " Fx "}}
    ticket = TicketCreate.model_validate(data)
    assert (ticket.assigned_to, ticket.tags, ticket.metadata.browser) == ("al", ("vip",), "Fx")


def test_null_is_accepted_only_for_nullable_fields(payload: Payload) -> None:
    nullable = {"assigned_to": None, "metadata": {"browser": None, "device_type": None}}
    TicketCreate.model_validate(payload | nullable)

    fields = [*payload, "category", "priority", "status", "tags", "metadata"]
    assert invalid_fields(TicketCreate, dict.fromkeys(fields)) == set(fields)
    assert invalid_fields(TicketCreate, payload | {"metadata": {"source": None}}) == {
        "metadata.source"
    }


@pytest.mark.parametrize(
    "field",
    ["customer_id", "customer_email", "customer_name", "subject", "description", "assigned_to"],
)
def test_text_must_be_valid_unicode(payload: Payload, field: str) -> None:
    assert invalid_fields(TicketCreate, payload | {field: "jo@example.com \ud800"}) == {field}


def test_tags_and_browser_must_be_valid_unicode(payload: Payload) -> None:
    data = payload | {"tags": ["\ud800"], "metadata": {"browser": "\ud800"}}
    assert invalid_fields(TicketCreate, data) == {"tags.0", "metadata.browser"}


def test_emoji_is_valid_text_and_counts_as_one_character(payload: Payload) -> None:
    assert TicketCreate.model_validate(payload | {"subject": "😀" * 200}).subject == "😀" * 200


@pytest.mark.parametrize("model", [TicketCreate, TicketUpdate])
def test_unknown_and_server_owned_fields_are_rejected_by_name(
    update_payload: Payload, model: type[BaseModel]
) -> None:
    data = update_payload | dict.fromkeys(SERVER_OWNED) | {"subjct": "typo"}
    assert invalid_fields(model, data) == SERVER_OWNED | {"subjct"}
    assert invalid_fields(model, update_payload | {"metadata": {"os": "x"}}) == {"metadata.os"}


def test_stored_ticket_is_deeply_immutable(update_payload: Payload) -> None:
    ticket = Ticket.model_validate(
        update_payload
        | {
            "id": "6f1e1c1a-9a53-4c5e-8a0e-0f6d0d8f2b11",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "resolved_at": None,
            "tags": ["vip"],
        }
    )
    with pytest.raises(ValidationError):
        ticket.subject = "changed"
    with pytest.raises(ValidationError):
        ticket.metadata.browser = "changed"
    assert isinstance(ticket.tags, tuple)


def test_tags_at_the_limit_are_valid_and_one_more_is_one_problem(payload: Payload) -> None:
    ticket = TicketCreate.model_validate(payload | {"tags": ["x"] * MAX_TAGS})
    assert len(ticket.tags) == MAX_TAGS
    for tag in ("x", 1):
        assert invalid_fields(TicketCreate, payload | {"tags": [tag] * (MAX_TAGS + 1)}) == {"tags"}


def test_more_fields_than_the_limit_are_one_problem(payload: Payload) -> None:
    extra = {f"x{number}": 1 for number in range(MAX_FIELDS - len(payload))}
    assert invalid_fields(TicketCreate, payload | extra) == set(extra)
    assert invalid_fields(TicketCreate, payload | extra | {"one_more": 1}) == {""}
    many = {f"x{number}": 1 for number in range(MAX_FIELDS + 1)}
    assert invalid_fields(TicketCreate, payload | {"metadata": many}) == {"metadata"}
