"""XML: <tickets><ticket>…</ticket></tickets>. Read strictly (D33): nothing is lost silently."""

import re
from collections import Counter
from collections.abc import Iterator
from io import BytesIO
from typing import Any, NoReturn
from xml.etree.ElementTree import Element, TreeBuilder
from xml.etree.ElementTree import ParseError as XmlError
from xml.parsers.expat import ErrorString

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import DefusedXMLParser, iterparse

from ticket_system.details import ErrorDetail
from ticket_system.models import (
    MAX_FIELDS,
    MAX_TAGS,
    TOO_MANY_FIELDS,
    TOO_MANY_TAGS,
    Metadata,
    TicketCreate,
)
from ticket_system.parsers.base import (
    RECORD,
    InvalidRecord,
    ParseError,
    RawRecord,
    check_count,
    check_problems,
    decode,
    invalid,
)

ROOT = "tickets"
TICKET = "ticket"
MAX_DEPTH = 100

TICKET_FIELDS = frozenset(TicketCreate.model_fields)
METADATA_FIELDS = frozenset(Metadata.model_fields)

DECLARED_ENCODING = re.compile(r"""<\?xml\s[^>]*?\bencoding\s*=\s*["']([^"']*)""")


def parse_xml(content: bytes) -> list[RawRecord]:
    text = decode(content)
    declared = DECLARED_ENCODING.match(text)
    if declared and declared[1].lower() != "utf-8":
        raise ParseError("The XML file must declare UTF-8 or no encoding")
    try:
        records = list(_read_records(text.encode()))
    except XmlError as exc:
        # The exception's own text can name an entity of the file.
        line, column = exc.position
        reason = ErrorString(exc.code)
        raise ParseError(f"Malformed XML at line {line}, column {column}: {reason}") from None
    except DefusedXmlException:
        raise ParseError("Malformed XML: a DTD is not allowed") from None
    except (LookupError, ValueError):
        raise ParseError("Malformed XML: unsupported encoding") from None
    check_count(len(records))
    return records


class _Builder(TreeBuilder):
    """Rejects namespaces: their URI becomes a part of every element name, so one long URI would
    be copied into each element and each reported problem."""

    def start_ns(self, _prefix: str, _uri: str) -> NoReturn:
        # Raised while expat reads, because iterparse reports events only after a whole chunk.
        raise ParseError("Malformed XML: namespaces are not allowed")


def _read_records(content: bytes) -> Iterator[RawRecord]:
    depth = 0
    count = 0
    problems = 0
    parser = DefusedXMLParser(target=_Builder(), forbid_dtd=True)
    for event, element in iterparse(BytesIO(content), events=("start", "end"), parser=parser):
        if event == "start":
            depth += 1
            if depth == 1:
                _check_root(element)
            elif depth == 2:
                count += 1
                check_count(count)
            elif depth > MAX_DEPTH:
                raise ParseError("Malformed XML: nested too deeply")
        else:
            depth -= 1
            if depth == 1:
                record = _read_ticket(element)
                if isinstance(record, InvalidRecord):
                    problems += len(record.details)
                    check_problems(problems)
                yield record
            elif depth == 0 and _has_text(element):
                raise ParseError("The root element must not contain text")


def _check_root(root: Element) -> None:
    if root.tag != ROOT:
        raise ParseError(f"The root element must be <{ROOT}>")
    if root.attrib:
        raise ParseError("The root element must not have attributes")


def _read_ticket(ticket: Element) -> RawRecord:
    if ticket.tag != TICKET:
        return invalid(f"Must be a <{TICKET}> element")
    if len(ticket) > MAX_FIELDS:
        return invalid(TOO_MANY_FIELDS)
    problems: list[ErrorDetail] = []
    record = _read_fields(ticket, RECORD, "", TICKET_FIELDS, problems)
    return InvalidRecord(problems, record) if problems else record


def _read_fields(
    parent: Element, name: str, prefix: str, known: frozenset[str], problems: list[ErrorDetail]
) -> dict[str, Any]:
    """Read the children as fields; add every structural problem to `problems`."""
    _check_container(parent, name, problems)
    for tag, count in Counter(child.tag for child in parent).items():
        if count > 1:
            problems.append(ErrorDetail(field=prefix + tag, message="Must not be repeated"))
    fields: dict[str, Any] = {}
    for child in parent:
        field = prefix + child.tag
        value: Any
        if field == "tags":
            value = _read_tags(child, problems)
        elif field == "metadata":
            value = _read_metadata(child, problems)
        else:
            value = _read_text(child, field, problems)
        # A blank unknown field is kept, so that the model rejects it by name.
        if value or child.tag not in known:
            fields[child.tag] = value
    return fields


def _read_metadata(element: Element, problems: list[ErrorDetail]) -> dict[str, Any]:
    if len(element) > MAX_FIELDS:
        problems.append(ErrorDetail(field="metadata", message=TOO_MANY_FIELDS))
        return {}
    return _read_fields(element, "metadata", "metadata.", METADATA_FIELDS, problems)


def _read_tags(element: Element, problems: list[ErrorDetail]) -> list[str]:
    if len(element) > MAX_TAGS:
        problems.append(ErrorDetail(field="tags", message=TOO_MANY_TAGS))
        return []
    _check_container(element, "tags", problems)
    tags = []
    for index, child in enumerate(element):
        field = f"tags.{index}"
        if child.tag != "tag":
            problems.append(ErrorDetail(field=field, message="Must be a <tag> element"))
        elif text := _read_text(child, field, problems):
            tags.append(text)
    return tags


def _read_text(element: Element, field: str, problems: list[ErrorDetail]) -> str:
    """The text of a field, or "" for a blank one, which counts as not supplied (D34)."""
    if element.attrib:
        problems.append(ErrorDetail(field=field, message="Must not have attributes"))
    if len(element):
        problems.append(ErrorDetail(field=field, message="Must not contain elements"))
    text = element.text or ""
    return text if text.strip() else ""


def _check_container(element: Element, field: str, problems: list[ErrorDetail]) -> None:
    if element.attrib:
        problems.append(ErrorDetail(field=field, message="Must not have attributes"))
    if _has_text(element):
        problems.append(ErrorDetail(field=field, message="Must not contain text"))


def _has_text(element: Element) -> bool:
    texts = [element.text, *(child.tail for child in element)]
    return any(text and text.strip() for text in texts)
