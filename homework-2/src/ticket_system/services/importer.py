"""Bulk import: every record follows the rules of a created ticket (FR-6)."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from ticket_system.details import ErrorDetail, to_details
from ticket_system.models import TicketCreate
from ticket_system.parsers.base import RECORD, InvalidRecord, RawRecord, check_problems
from ticket_system.parsers.csv_parser import parse_csv
from ticket_system.parsers.json_parser import parse_json
from ticket_system.parsers.xml_parser import parse_xml
from ticket_system.services.tickets import TicketService

Parser = Callable[[bytes], list[RawRecord]]

PARSERS: dict[str, Parser] = {".csv": parse_csv, ".json": parse_json, ".xml": parse_xml}


class UnsupportedFormatError(Exception):
    """The file name has none of the supported extensions."""


class RecordError(BaseModel):
    """A failed record; numbers start from 1."""

    record: int
    details: list[ErrorDetail]


class ImportSummary(BaseModel):
    total: int
    successful: int
    failed: int
    errors: list[RecordError]


class ImportService:
    def __init__(self, tickets: TicketService) -> None:
        self._tickets = tickets

    def run(self, filename: str, content: bytes, auto_classify: bool = False) -> ImportSummary:
        """Store the valid records and report the others."""
        records = find_parser(filename)(content)
        valid: list[TicketCreate] = []
        errors: list[RecordError] = []
        problems = 0
        for number, record in enumerate(records, 1):
            result = validate(record)
            if isinstance(result, TicketCreate):
                valid.append(result)
            else:
                problems += len(result)
                check_problems(problems)
                errors.append(RecordError(record=number, details=result))
        self._tickets.create_many(valid, auto_classify)
        return ImportSummary(
            total=len(records), successful=len(valid), failed=len(errors), errors=errors
        )


def find_parser(filename: str) -> Parser:
    name = filename.lower()
    for extension, parser in PARSERS.items():
        if name.endswith(extension):
            return parser
    raise UnsupportedFormatError


def validate(record: RawRecord) -> TicketCreate | list[ErrorDetail]:
    if not isinstance(record, InvalidRecord):
        return check_rules(record)
    if record.data is None:
        return record.details
    result = check_rules(record.data)
    if isinstance(result, TicketCreate):
        return record.details
    return record.details + [
        detail
        for detail in result
        if not any(is_within(detail.field, known.field) for known in record.details)
    ]


def check_rules(data: dict[str, Any]) -> TicketCreate | list[ErrorDetail]:
    try:
        return TicketCreate.model_validate(data)
    except ValidationError as exc:
        return [ErrorDetail(**detail) for detail in to_details(exc.errors(), whole=RECORD)]


def is_within(field: str, parent: str) -> bool:
    """A field whose structure is wrong was not read fully, so its other problems may be false."""
    return field == parent or field.startswith(f"{parent}.")
