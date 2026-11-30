"""XML import (FR-6)."""

import re
import tracemalloc
from collections.abc import Callable
from typing import Any
from xml.etree import ElementTree

import pytest
from conftest import Upload, failures, file_problem, fixture_bytes

from ticket_system.parsers import xml_parser
from ticket_system.parsers.base import MAX_PROBLEMS, MAX_RECORDS, ParseError
from ticket_system.parsers.xml_parser import MAX_DEPTH, parse_xml

Stored = Callable[[], list[dict[str, Any]]]

FIELDS = (
    "<customer_id>C-1</customer_id><customer_email>jo@example.com</customer_email>"
    "<customer_name>Jo Smith</customer_name><subject>Cannot print</subject>"
    "<description>The printer stays silent.</description>"
)


def tickets(*bodies: str) -> str:
    return f"<tickets>{''.join(f'<ticket>{body}</ticket>' for body in bodies)}</tickets>"


def test_sample_file_imports_completely(upload: Upload, stored: Stored) -> None:
    content = fixture_bytes("sample_tickets.xml")
    response = upload("sample_tickets.xml", content)
    assert response.json() == {"total": 30, "successful": 30, "failed": 0, "errors": []}
    for ticket, record in zip(stored(), ElementTree.fromstring(content), strict=True):
        assert ticket["customer_email"] == record.findtext("customer_email")
        assert ticket["tags"] == [tag.text for tag in record.iterfind("tags/tag")]
        assert ticket["metadata"]["source"] == record.findtext("metadata/source")


def test_nested_fields_reach_the_ticket(upload: Upload, stored: Stored) -> None:
    body = (
        f"{FIELDS}<status>closed</status><tags><tag>vip</tag><tag>a &amp; b</tag></tags>"
        "<metadata><source>phone</source><browser>Firefox</browser>"
        "<device_type>tablet</device_type></metadata>"
    )
    assert failures(upload("a.xml", tickets(body))) == {}
    ticket = stored()[0]
    assert ticket["tags"] == ["vip", "a & b"]
    assert ticket["metadata"] == {"source": "phone", "browser": "Firefox", "device_type": "tablet"}
    assert ticket["resolved_at"] == ticket["created_at"]


def test_mixed_file_stores_valid_records_and_reports_the_others(
    upload: Upload, stored: Stored
) -> None:
    response = upload("mixed.xml", fixture_bytes("invalid/mixed_records.xml"))
    assert failures(response) == {
        2: {"customer_email", "description"},
        4: {"priority", "metadata.source"},
    }
    assert [ticket["customer_id"] for ticket in stored()] == ["CUST-1000", "CUST-1002"]


def test_blank_elements_are_not_supplied(upload: Upload, stored: Stored) -> None:
    body = (
        f"{FIELDS}<status/><assigned_to>\n  </assigned_to><tags> <tag/> <tag>vip</tag> </tags>"
        "<metadata><browser></browser></metadata>"
    )
    assert failures(upload("a.xml", tickets(body))) == {}
    ticket = stored()[0]
    assert (ticket["status"], ticket["assigned_to"], ticket["tags"]) == ("new", None, ["vip"])
    assert ticket["metadata"] == {"source": "api", "browser": None, "device_type": None}


def test_an_empty_ticket_reports_every_required_field(upload: Upload) -> None:
    assert failures(upload("a.xml", tickets(""))) == {
        1: {"customer_id", "customer_email", "customer_name", "subject", "description"}
    }


def test_comments_and_cdata_inside_text_lose_nothing(upload: Upload, stored: Stored) -> None:
    body = FIELDS.replace("Cannot print", "Can<!-- x -->not <![CDATA[<print>]]>")
    assert failures(upload("a.xml", tickets(body))) == {}
    assert stored()[0]["subject"] == "Cannot <print>"


@pytest.mark.parametrize(
    ("opening", "closing", "field"),
    [("", "", "record"), ("<tags>", "</tags>", "tags"), ("<metadata>", "</metadata>", "metadata")],
)
def test_one_record_cannot_produce_an_unlimited_report(
    upload: Upload, stored: Stored, opening: str, closing: str, field: str
) -> None:
    elements = "".join(f"<a{number}/>" for number in range(300_000))
    response = upload("a.xml", tickets(FIELDS + opening + elements + closing))
    assert failures(response) == {1: {field}}
    assert len(response.content) < 1000
    assert stored() == []


def test_comments_and_whitespace_are_ignored(upload: Upload, stored: Stored) -> None:
    text = f"<tickets>\n <!-- one -->\n <ticket>\n{FIELDS}\n <!-- two -->\n</ticket>\n</tickets>"
    assert failures(upload("a.xml", text)) == {}
    assert stored()[0]["subject"] == "Cannot print"


@pytest.mark.parametrize(
    ("body", "field", "message"),
    [
        ("<subject>Again</subject>", "subject", "Must not be repeated"),
        ("<tags/><tags/>", "tags", "Must not be repeated"),
        ("<metadata><source/><source/></metadata>", "metadata.source", "Must not be repeated"),
        ('<status lang="en">new</status>', "status", "Must not have attributes"),
        ('<tags a="1"/>', "tags", "Must not have attributes"),
        ('<tags><tag a="1">x</tag></tags>', "tags.0", "Must not have attributes"),
        ('<metadata a="1"/>', "metadata", "Must not have attributes"),
        ("<status><b>new</b></status>", "status", "Must not contain elements"),
        ("<tags><tag><b/></tag></tags>", "tags.0", "Must not contain elements"),
        ("<tags>vip</tags>", "tags", "Must not contain text"),
        ("<tags><label>vip</label></tags>", "tags.0", "Must be a <tag> element"),
        ("<metadata>web</metadata>", "metadata", "Must not contain text"),
        ("stray", "record", "Must not contain text"),
    ],
)
def test_unexpected_structure_fails_the_record_alone(
    upload: Upload, stored: Stored, body: str, field: str, message: str
) -> None:
    response = upload("a.xml", tickets(FIELDS + body, FIELDS))
    assert failures(response) == {1: {field}}
    assert response.json()["errors"][0]["details"][0]["message"] == message
    assert len(stored()) == 1


def test_unknown_elements_fail_the_record(upload: Upload) -> None:
    body = f"{FIELDS}<colour>red</colour><id>1</id><metadata><os>x</os></metadata>"
    blank = f"{FIELDS}<colour/><id/><metadata><os/></metadata>"
    expected = {"colour", "id", "metadata.os"}
    assert failures(upload("a.xml", tickets(body, blank))) == {1: expected, 2: expected}


def test_structural_and_field_problems_are_reported_together(upload: Upload) -> None:
    body = (
        "<customer_id>C-1</customer_id><customer_email>bad</customer_email><customer_name/>"
        "<subject><b/></subject><description>The printer stays silent.</description>"
        '<status lang="en">new</status><metadata a="1"><source>fax</source></metadata>stray'
    )
    response = upload("a.xml", tickets(body))
    details = response.json()["errors"][0]["details"]
    assert sorted(detail["field"] for detail in details) == [
        "customer_email",
        "customer_name",
        "metadata",
        "record",
        "status",
        "subject",
    ]


def test_ticket_attributes_and_other_children_fail_the_record(upload: Upload) -> None:
    text = f'<tickets><ticket id="1">{FIELDS}</ticket><request/><ticket>{FIELDS}</ticket></tickets>'
    assert failures(upload("a.xml", text)) == {1: {"record"}, 2: {"record"}}


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("truncated.xml", "Malformed XML at line 4, column 0: no element found"),
        ("entity_expansion.xml", "a DTD is not allowed"),
        ("external_entity.xml", "a DTD is not allowed"),
        ("wrong_root.xml", "must be <tickets>"),
        ("no_records.xml", "no records"),
        ("declared_latin1.xml", "must declare UTF-8"),
    ],
)
def test_an_invalid_file_is_rejected_and_stores_nothing(
    upload: Upload, stored: Stored, name: str, message: str
) -> None:
    assert message in file_problem(upload(name, fixture_bytes(f"invalid/{name}")))
    assert stored() == []


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no records"),
        ('<tickets a="1"><ticket/></tickets>', "must not have attributes"),
        ("<tickets>private<ticket/></tickets>", "must not contain text"),
        ("<tickets><ticket/>private</tickets>", "must not contain text"),
        ("<tickets><ticket>&private;</ticket></tickets>", "undefined entity"),
        (f"{tickets(FIELDS)}<tickets/>", "junk after document element"),
        ("<a>" * 300_000 + "</a>" * 300_000, "must be <tickets>"),
        ("<tickets>" + "<a>" * 300_000 + "</a>" * 300_000 + "</tickets>", "nested too deeply"),
        ("<?xml version='1.0' encoding='utf8'?><tickets/>", "must declare UTF-8"),
        ("<?xml version='1.0' encoding='big5'?><tickets/>", "must declare UTF-8"),
    ],
)
def test_hostile_or_empty_content_is_rejected(
    upload: Upload, stored: Stored, text: str, message: str
) -> None:
    response = upload("a.xml", text)
    assert message in file_problem(response)
    assert "private" not in response.text
    assert stored() == []


def test_the_nesting_limit(upload: Upload) -> None:
    def nested(depth: int) -> str:
        inner = depth - 2
        # With valid fields: their problems are reported together with the structure (D33).
        return tickets(FIELDS + "<a>" * inner + "</a>" * inner)

    assert failures(upload("a.xml", nested(MAX_DEPTH))) == {1: {"a"}}
    assert "nested too deeply" in file_problem(upload("a.xml", nested(MAX_DEPTH + 1)))


def test_other_encodings_are_rejected(upload: Upload) -> None:
    text = f"<?xml version='1.0' encoding='utf-16'?>{tickets(FIELDS)}"
    assert "not valid UTF-8" in file_problem(upload("a.xml", text.encode("utf-16")))


@pytest.mark.parametrize("declaration", ["", "<?xml version='1.0' encoding='utf-8'?>"])
def test_bom_and_a_declared_utf8_are_accepted(upload: Upload, declaration: str) -> None:
    content = (declaration + tickets(FIELDS)).encode("utf-8-sig")
    assert failures(upload("a.xml", content)) == {}


def test_the_record_limit(upload: Upload, stored: Stored) -> None:
    at_limit = upload("a.xml", f"<tickets>{'<a/>' * MAX_RECORDS}</tickets>")
    assert at_limit.json()["failed"] == MAX_RECORDS
    over = upload("a.xml", f"<tickets>{'<a/>' * (MAX_RECORDS + 1)}</tickets>")
    assert file_problem(over) == "The file has more than 10000 records"
    assert stored() == []


@pytest.mark.parametrize("encoding", ["nope", "big5"])
def test_an_encoding_the_parser_cannot_use_is_malformed(
    upload: Upload, monkeypatch: pytest.MonkeyPatch, encoding: str
) -> None:
    # The declaration check stops these first; without it they must not become a 500.
    monkeypatch.setattr(xml_parser, "DECLARED_ENCODING", re.compile("never"))
    text = f"<?xml version='1.0' encoding='{encoding}'?>{tickets(FIELDS)}"
    assert "unsupported encoding" in file_problem(upload("a.xml", text))


@pytest.mark.parametrize(
    "text",
    [
        f'<tickets xmlns="private"><ticket>{FIELDS}</ticket></tickets>',
        f'<tickets xmlns:a="private"><ticket>{FIELDS}</ticket></tickets>',
        f'<tickets><ticket xmlns:a="private">{FIELDS}</ticket></tickets>',
        f'<tickets><ticket>{FIELDS}<a:id xmlns:a="private"/></ticket></tickets>',
    ],
)
def test_namespaces_are_rejected(upload: Upload, stored: Stored, text: str) -> None:
    response = upload("a.xml", text)
    assert file_problem(response) == "Malformed XML: namespaces are not allowed"
    assert "private" not in response.text
    assert stored() == []


def test_a_long_namespace_is_not_copied_into_every_name() -> None:
    uri = "u" * 100_000
    names = "".join(f"<a:x{number}/>" for number in range(1000))
    content = f'<tickets xmlns:a="{uri}"><ticket>{names}</ticket></tickets>'.encode()
    tracemalloc.start()
    try:
        with pytest.raises(ParseError):
            parse_xml(content)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    # Copying the URI into 1000 names would take 100 MB.
    assert peak < 5_000_000


def test_structural_problems_are_counted_while_reading(upload: Upload, stored: Stored) -> None:
    bad = f"{FIELDS}<tags>{'<a/>' * 50}</tags>"
    at_limit = tickets(*[bad] * (MAX_PROBLEMS // 50))
    assert len(parse_xml(at_limit.encode())) == MAX_PROBLEMS // 50
    over = tickets(*[bad] * (MAX_PROBLEMS // 50 + 1))
    with pytest.raises(ParseError, match="more than 100000 problems"):
        parse_xml(over.encode())
    assert "problems" in file_problem(upload("a.xml", over))
    assert stored() == []
