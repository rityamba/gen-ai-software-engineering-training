"""JSON: an array of tickets."""

import json
from typing import NoReturn

from ticket_system.parsers.base import ParseError, RawRecord, check_count, decode, invalid


def parse_json(content: bytes) -> list[RawRecord]:
    text = decode(content)
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise ParseError(f"Malformed JSON at line {exc.lineno}, column {exc.colno}") from None
    except ValueError:
        raise ParseError("Malformed JSON: a number is not allowed") from None
    except RecursionError:
        raise ParseError("Malformed JSON: nested too deeply") from None
    if not isinstance(data, list):
        raise ParseError("The JSON file must be an array of tickets")
    check_count(len(data))
    return [item if isinstance(item, dict) else invalid("Must be an object") for item in data]


def _reject_constant(_: str) -> NoReturn:
    """NaN and Infinity are not JSON, but Python accepts them."""
    raise ValueError
