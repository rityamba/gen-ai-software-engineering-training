"""JSON import (FR-6)."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from conftest import Upload, failures, file_problem, fixture_bytes

from ticket_system.parsers.base import MAX_PROBLEMS, MAX_RECORDS

Payload = dict[str, Any]
Stored = Callable[[], list[Payload]]


def test_sample_file_imports_completely(upload: Upload, stored: Stored) -> None:
    content = fixture_bytes("sample_tickets.json")
    response = upload("sample_tickets.json", content)
    assert response.json() == {"total": 20, "successful": 20, "failed": 0, "errors": []}
    for ticket, record in zip(stored(), json.loads(content), strict=True):
        assert ticket["customer_email"] == record["customer_email"]
        assert ticket["tags"] == record.get("tags", [])
        assert record["metadata"].items() <= ticket["metadata"].items()


def test_mixed_file_stores_valid_records_and_reports_the_others(
    upload: Upload, stored: Stored
) -> None:
    response = upload("mixed.json", fixture_bytes("invalid/mixed_records.json"))
    assert failures(response) == {
        2: {"customer_email", "description"},
        4: {"priority", "metadata.source"},
    }
    assert [ticket["customer_id"] for ticket in stored()] == ["CUST-1000", "CUST-1002"]


def test_unknown_and_server_owned_fields_fail_the_record(upload: Upload, payload: Payload) -> None:
    record = payload | {"id": "x", "resolved_at": None, "body": 1, "metadata": {"os": "x"}}
    response = upload("a.json", json.dumps([record, payload]))
    assert failures(response) == {1: {"id", "resolved_at", "body", "metadata.os"}}


def test_elements_that_are_not_objects_fail_alone(
    upload: Upload, stored: Stored, payload: Payload
) -> None:
    response = upload("a.json", json.dumps([1, payload, None, [payload], "private"]))
    assert failures(response) == {number: {"record"} for number in (1, 3, 4, 5)}
    assert "private" not in response.text
    assert len(stored()) == 1


def test_one_record_cannot_produce_an_unlimited_report(upload: Upload, stored: Stored) -> None:
    fields = ",".join(f'"f{number}":1' for number in range(400_000))
    for text in ('[{"tags":[' + "1," * 2_000_000 + "1]}]", f"[{{{fields}}}]"):
        response = upload("a.json", text)
        assert response.json()["failed"] == 1
        assert len(response.content) < 1000
    assert stored() == []


def test_null_and_blank_optional_text_follow_the_api_rules(
    upload: Upload, payload: Payload
) -> None:
    records = [
        payload | {"assigned_to": None},
        payload | {"status": None},
        payload | {"tags": [""]},
    ]
    assert failures(upload("a.json", json.dumps(records))) == {2: {"status"}, 3: {"tags.0"}}


def test_bom_is_accepted(upload: Upload, payload: Payload) -> None:
    content = json.dumps([payload]).encode("utf-8-sig")
    assert failures(upload("a.json", content)) == {}


def test_invalid_unicode_fails_the_record(upload: Upload, payload: Payload) -> None:
    text = json.dumps([payload | {"subject": "\ud800"}, {"\ud800": 1}, payload])
    assert failures(upload("a.json", text)) == {1: {"subject"}, 2: {"record"}}


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("truncated.json", "Malformed JSON at line 3, column 1"),
        ("not_an_array.json", "must be an array"),
        ("empty_array.json", "no records"),
        ("nan.json", "a number is not allowed"),
    ],
)
def test_an_invalid_file_is_rejected_and_stores_nothing(
    upload: Upload, stored: Stored, name: str, message: str
) -> None:
    assert message in file_problem(upload(name, fixture_bytes(f"invalid/{name}")))
    assert stored() == []


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "no records"),
        (b" \n ", "no records"),
        ("[]".encode("utf-16"), "not valid UTF-8"),
        (b"[-Infinity]", "a number is not allowed"),
        (b"[" + b"9" * 5000 + b"]", "a number is not allowed"),
        (b"[" * 200_000 + b"]" * 200_000, "nested too deeply"),
        (b"1", "must be an array"),
    ],
)
def test_hostile_or_empty_content_is_rejected(
    upload: Upload, stored: Stored, content: bytes, message: str
) -> None:
    assert message in file_problem(upload("a.json", content))
    assert stored() == []


def test_the_record_limit(upload: Upload, stored: Stored) -> None:
    at_limit = upload("a.json", json.dumps([1] * MAX_RECORDS))
    assert at_limit.json()["failed"] == MAX_RECORDS
    over = upload("a.json", json.dumps([1] * (MAX_RECORDS + 1)))
    assert file_problem(over) == "The file has more than 10000 records"
    assert stored() == []


def test_the_limit_of_problems_in_all_records(
    upload: Upload, stored: Stored, payload: Payload
) -> None:
    # 50 invalid tags make 50 problems.
    full = payload | {"tags": [1] * 50}
    at_limit = upload("a.json", json.dumps([full] * (MAX_PROBLEMS // 50)))
    assert at_limit.json()["failed"] == MAX_PROBLEMS // 50
    one_more = [payload, *[full] * (MAX_PROBLEMS // 50), payload | {"subject": ""}]
    over = upload("a.json", json.dumps(one_more))
    assert file_problem(over) == "The file has more than 100000 problems"
    assert stored() == []


def test_a_file_of_empty_records_at_the_record_limit_is_processed(upload: Upload) -> None:
    response = upload("a.json", json.dumps([{}] * MAX_RECORDS))
    assert response.json()["failed"] == MAX_RECORDS
