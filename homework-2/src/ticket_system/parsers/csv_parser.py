"""CSV: a header row with ticket field names, then one ticket per row."""

import csv
from collections import Counter
from io import StringIO
from typing import Any

from ticket_system.models import Metadata, TicketCreate
from ticket_system.parsers.base import ParseError, RawRecord, check_count, decode, invalid

METADATA_COLUMNS = tuple(Metadata.model_fields)
REQUIRED_COLUMNS = tuple(
    name for name, field in TicketCreate.model_fields.items() if field.is_required()
)
COLUMNS = frozenset(TicketCreate.model_fields) - {"metadata"} | frozenset(METADATA_COLUMNS)

TAG_SEPARATOR = ";"
MAX_POSITIONS = 10


def parse_csv(content: bytes) -> list[RawRecord]:
    reader = csv.reader(StringIO(decode(content), newline=""), strict=True)
    header: list[str] | None = None
    records: list[RawRecord] = []
    try:
        for row in reader:
            if not row or (len(row) == 1 and not row[0].strip()):
                continue
            if header is None:
                header = _read_header(row)
                continue
            records.append(_read_row(header, row))
            check_count(len(records))
    except csv.Error as exc:
        raise ParseError(f"Malformed CSV near line {reader.line_num}: {exc}") from None
    check_count(len(records))
    return records


def _read_header(row: list[str]) -> list[str]:
    header = [name.strip() for name in row]
    counts = Counter(header)
    problems = [f"Missing column: {name}" for name in REQUIRED_COLUMNS if name not in counts]
    problems += [
        f"Duplicate column: {name}"
        for name, count in counts.items()
        if count > 1 and name in COLUMNS
    ]
    unknown = [position for position, name in enumerate(header, 1) if name not in COLUMNS]
    if unknown:
        # Named by position: without a header row these would be a customer's data (D31).
        positions = ", ".join(map(str, unknown[:MAX_POSITIONS]))
        problems.append(f"Unknown column at position: {positions}")
    if problems:
        raise ParseError(*problems)
    return header


def _read_row(header: list[str], row: list[str]) -> RawRecord:
    if len(row) > len(header):
        return invalid("Has more cells than the header")
    # A row may be shorter than the header: missing cells are not supplied.
    cells = {name: cell for name, cell in zip(header, row, strict=False) if cell.strip()}
    record: dict[str, Any] = {}
    metadata: dict[str, str] = {}
    for name, cell in cells.items():
        if name in METADATA_COLUMNS:
            metadata[name] = cell
        elif name == "tags":
            record[name] = [tag for tag in cell.split(TAG_SEPARATOR) if tag.strip()]
        else:
            record[name] = cell
    if metadata:
        record["metadata"] = metadata
    return record
