"""What every parser shares (§6). Messages never repeat file content (FR-6.9)."""

from dataclasses import dataclass
from typing import Any

from ticket_system.details import ErrorDetail

MAX_RECORDS = 10_000
# The limits on records, tags and fields do not limit their product (D36).
MAX_PROBLEMS = 100_000

NO_RECORDS = "The file has no records"
TOO_MANY_RECORDS = f"The file has more than {MAX_RECORDS} records"

# The field of a problem with a record as a whole.
RECORD = "record"


class ParseError(Exception):
    """The file as a whole cannot be read; nothing is imported."""

    def __init__(self, *messages: str) -> None:
        super().__init__(*messages)
        self.messages = messages


@dataclass(frozen=True)
class InvalidRecord:
    """A record whose structure is wrong; the other records are not affected.

    `data` holds the fields that could be read, so that their problems are reported too.
    """

    details: list[ErrorDetail]
    data: dict[str, Any] | None = None


RawRecord = dict[str, Any] | InvalidRecord


def invalid(message: str) -> InvalidRecord:
    return InvalidRecord([ErrorDetail(field=RECORD, message=message)])


def decode(content: bytes) -> str:
    """UTF-8 with or without BOM."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ParseError("The file is not valid UTF-8") from None
    if not text.strip():
        raise ParseError(NO_RECORDS)
    return text


def check_count(count: int) -> None:
    if count == 0:
        raise ParseError(NO_RECORDS)
    if count > MAX_RECORDS:
        raise ParseError(TOO_MANY_RECORDS)


def check_problems(count: int) -> None:
    if count > MAX_PROBLEMS:
        raise ParseError(f"The file has more than {MAX_PROBLEMS} problems")
