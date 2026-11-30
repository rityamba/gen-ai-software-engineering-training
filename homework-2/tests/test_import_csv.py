"""CSV import (FR-6)."""

import csv
from collections.abc import Callable
from io import StringIO
from typing import Any

import pytest
from conftest import Upload, failures, file_problem, fixture_bytes

from ticket_system.parsers.base import MAX_RECORDS

Stored = Callable[[], list[dict[str, Any]]]

HEADER = "customer_id,customer_email,customer_name,subject,description"
ROW = "C-1,jo@example.com,Jo Smith,Cannot print,The printer stays silent."


def test_sample_file_imports_completely(upload: Upload, stored: Stored) -> None:
    content = fixture_bytes("sample_tickets.csv")
    response = upload("sample_tickets.csv", content)
    assert response.status_code == 200
    assert response.json() == {"total": 50, "successful": 50, "failed": 0, "errors": []}
    rows = list(csv.DictReader(StringIO(content.decode())))
    assert [t["customer_email"] for t in stored()] == [row["customer_email"] for row in rows]


def test_every_column_reaches_the_ticket(upload: Upload, stored: Stored) -> None:
    extra = ",category,priority,status,assigned_to,tags,source,browser,device_type"
    values = ",bug_report,high,resolved,al,vip; printer,phone,Firefox,tablet"
    assert failures(upload("a.csv", f"{HEADER}{extra}\n{ROW}{values}\n")) == {}
    ticket = stored()[0]
    assert ticket["category"] == "bug_report"
    assert ticket["priority"] == "high"
    assert ticket["assigned_to"] == "al"
    assert ticket["tags"] == ["vip", "printer"]
    assert ticket["metadata"] == {"source": "phone", "browser": "Firefox", "device_type": "tablet"}
    assert ticket["resolved_at"] == ticket["created_at"]


def test_mixed_file_stores_valid_records_and_reports_the_others(
    upload: Upload, stored: Stored
) -> None:
    response = upload("mixed.csv", fixture_bytes("invalid/mixed_records.csv"))
    assert failures(response) == {
        2: {"customer_email", "description"},
        4: {"priority", "metadata.source"},
    }
    assert "not-an-email" not in response.text
    assert [ticket["customer_id"] for ticket in stored()] == ["CUST-1000", "CUST-1002"]


def test_a_file_whose_records_all_fail_is_still_processed(upload: Upload, stored: Stored) -> None:
    response = upload("a.csv", f"{HEADER}\n,,,,\n")
    assert failures(response) == {1: set(HEADER.split(","))}
    assert stored() == []


def test_the_same_file_twice_creates_the_tickets_twice(upload: Upload, stored: Stored) -> None:
    for _ in range(2):
        assert failures(upload("a.csv", f"{HEADER}\n{ROW}\n")) == {}
    tickets = stored()
    assert len(tickets) == 2
    assert tickets[0]["id"] != tickets[1]["id"]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_bom_and_line_endings_are_accepted(upload: Upload, newline: str) -> None:
    text = f"{HEADER}\n{ROW}\n".replace("\n", newline)
    assert failures(upload("a.csv", text.encode("utf-8-sig"))) == {}


def test_quoted_cells_may_contain_commas_quotes_and_line_breaks(
    upload: Upload, stored: Stored
) -> None:
    row = 'C-1,jo@example.com,"Smith, Jo","Says ""no""","First line.\nSecond line."'
    assert failures(upload("a.csv", f"{HEADER}\n{row}\n")) == {}
    ticket = stored()[0]
    assert ticket["customer_name"] == "Smith, Jo"
    assert ticket["subject"] == 'Says "no"'
    assert ticket["description"] == "First line.\nSecond line."


def test_spaces_in_the_header_and_blank_lines_are_ignored(upload: Upload, stored: Stored) -> None:
    text = f"\n  \n {HEADER.replace(',', ' , ')} \n\n{ROW}\n  \n{ROW}\n \t \n"
    assert failures(upload("a.csv", text)) == {}
    assert len(stored()) == 2


def test_blank_cells_and_tag_pieces_are_not_supplied(upload: Upload, stored: Stored) -> None:
    text = f"{HEADER},status,assigned_to,tags,browser\n{ROW},,  ,vip;; printer; , \n"
    assert failures(upload("a.csv", text)) == {}
    ticket = stored()[0]
    assert ticket["status"] == "new"
    assert ticket["assigned_to"] is None
    assert ticket["tags"] == ["vip", "printer"]
    assert ticket["metadata"] == {"source": "api", "browser": None, "device_type": None}


def test_extra_cells_fail_the_record_and_missing_cells_are_not_supplied(
    upload: Upload, stored: Stored
) -> None:
    text = f"{HEADER},status\n{ROW},new,extra\n{ROW}\nC-2\n"
    assert failures(upload("a.csv", text)) == {
        1: {"record"},
        3: {"customer_email", "customer_name", "subject", "description"},
    }
    assert len(stored()) == 1


@pytest.mark.parametrize(
    ("header", "message"),
    [
        (HEADER.replace("customer_email,", ""), "Missing column: customer_email"),
        (f"{HEADER},subject", "Duplicate column: subject"),
        (f"{HEADER},secret,", "Unknown column at position: 6, 7"),
        (f"{HEADER},metadata", "Unknown column at position: 6"),
        (f"{HEADER},id,created_at", "Unknown column at position: 6, 7"),
    ],
)
def test_a_wrong_header_rejects_the_file(
    upload: Upload, stored: Stored, header: str, message: str
) -> None:
    response = upload("a.csv", f"{header}\n{ROW}\n")
    assert file_problem(response) == message
    assert "secret" not in response.text
    assert stored() == []


def test_a_file_without_a_header_reports_every_problem_but_no_content(upload: Upload) -> None:
    response = upload("a.csv", f"{ROW}\n{ROW}\n")
    problem = file_problem(response)
    assert all(f"Missing column: {name}" in problem for name in HEADER.split(","))
    assert "Unknown column at position: 1, 2, 3, 4, 5" in problem
    assert "jo@example.com" not in response.text


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("unclosed_quote.csv", "Malformed CSV near line 2"),
        ("missing_column.csv", "Missing column: customer_email"),
        ("unknown_column.csv", "Unknown column at position: 6"),
        ("header_only.csv", "no records"),
        ("empty.csv", "no records"),
        ("not_utf8.csv", "not valid UTF-8"),
    ],
)
def test_an_invalid_file_is_rejected_and_stores_nothing(
    upload: Upload, stored: Stored, name: str, message: str
) -> None:
    assert message in file_problem(upload(name, fixture_bytes(f"invalid/{name}")))
    assert stored() == []


def test_a_malformed_row_after_valid_ones_stores_nothing(upload: Upload, stored: Stored) -> None:
    text = f'{HEADER}\n{ROW}\n"x"y,jo@example.com,Jo,S,Ten characters\n'
    assert "Malformed CSV near line 3" in file_problem(upload("a.csv", text))
    assert stored() == []


def test_an_oversized_cell_is_malformed(upload: Upload) -> None:
    text = f"{HEADER}\nC-1,jo@example.com,Jo,S,{'x' * 200_000}\n"
    assert "field larger than field limit" in file_problem(upload("a.csv", text))


def test_the_record_limit(upload: Upload, stored: Stored) -> None:
    at_limit = upload("a.csv", f"{HEADER}\n" + "x\n" * MAX_RECORDS)
    assert at_limit.json()["failed"] == MAX_RECORDS
    over = upload("a.csv", f"{HEADER}\n" + "x\n" * (MAX_RECORDS + 1))
    assert file_problem(over) == "The file has more than 10000 records"
    assert stored() == []
