"""Benchmarks (Task 3). The thresholds catch large regressions only.

They are about 5 times the median measured on the machine named in technical plan §10, with
coverage on. `uv run pytest tests/test_performance.py -rP` shows the current medians.
"""

import time
from collections.abc import Callable
from functools import partial
from statistics import median
from typing import Any

import httpx
from conftest import simultaneously
from httpx import Response

from ticket_system.limits import MAX_FILE_BYTES
from ticket_system.parsers.base import MAX_RECORDS
from ticket_system.services.classifier import classify

Payload = dict[str, Any]

CSV_HEADER = "customer_id,customer_email,customer_name,subject,description\n"
CLASSIFY = {"auto_classify": "true"}
MEASUREMENTS = 20
# For imports and threads, which take long.
FEW_MEASUREMENTS = 5
# For the largest import, which takes seconds.
FEWEST_MEASUREMENTS = 3


def check(
    name: str, threshold_ms: float, action: Callable[[], object], measurements: int = MEASUREMENTS
) -> None:
    """Warm up once, then compare the median with the threshold."""
    action()
    durations = []
    for _ in range(measurements):
        start = time.perf_counter()
        action()
        durations.append((time.perf_counter() - start) * 1000)
    result = median(durations)
    print(f"{name}: median {result:.2f} ms, threshold {threshold_ms} ms")
    assert result <= threshold_ms, f"{name}: {result:.2f} ms is over {threshold_ms} ms"


def expect(status: int, send: Callable[[], Response]) -> Response:
    response = send()
    assert response.status_code == status, response.text
    return response


def csv_records(count: int, description: str) -> bytes:
    rows = (
        f"C-{number},jo.{number}@example.com,Jo Smith,Ticket {number},{description}\n"
        for number in range(count)
    )
    return (CSV_HEADER + "".join(rows)).encode()


def import_file(http: httpx.Client, content: bytes, records: int) -> None:
    response = expect(
        200,
        partial(http.post, "/tickets/import", params=CLASSIFY, files={"file": ("a.csv", content)}),
    )
    assert response.json()["successful"] == records


def test_create_one_ticket(http: httpx.Client, payload: Payload) -> None:
    check("Create one ticket", 5, lambda: expect(201, partial(http.post, "/tickets", json=payload)))


def test_classify_one_long_ticket() -> None:
    # The only keyword comes last, so every rule reads the whole text.
    description = ("nothing to see here, " * 100)[:1992] + " refund."
    assert len(description) == 2000
    assert classify("Hello", description).keywords_found == ("refund",)
    check("Classify one 2000-character ticket", 8, lambda: classify("Hello", description))


def test_import_1000_records_with_classification(http: httpx.Client) -> None:
    content = csv_records(1000, "I want a refund for the last invoice")
    check(
        "Import 1000 CSV records with classification",
        800,
        lambda: import_file(http, content, 1000),
        FEW_MEASUREMENTS,
    )


def test_import_the_largest_file_with_classification(http: httpx.Client) -> None:
    """BR-003 of Phase 3: 10,000 records and almost 5 MB at once."""
    content = csv_records(MAX_RECORDS, ("nothing to see here " * 25)[:465] + " refund")
    assert 0.98 * MAX_FILE_BYTES < len(content) <= MAX_FILE_BYTES
    check(
        "Import the largest CSV file with classification",
        20_000,
        lambda: import_file(http, content, MAX_RECORDS),
        FEWEST_MEASUREMENTS,
    )


def test_list_1000_tickets_with_two_filters(http: httpx.Client) -> None:
    plain, matching = "I have a question", "I want a refund asap"
    import_file(http, csv_records(450, plain), 450)
    import_file(http, csv_records(100, matching), 100)
    import_file(http, csv_records(450, "I want a refund"), 450)
    assert len(http.get("/tickets").json()) == 1000
    filters = {"category": "billing_question", "priority": "high"}
    read = partial(expect, 200, partial(http.get, "/tickets", params=filters))
    assert len(read().json()) == 100
    check("List 1000 tickets with two filters, 100 matches", 15, read)


def test_100_reads_by_20_threads(http: httpx.Client, payload: Payload) -> None:
    url = expect(201, partial(http.post, "/tickets", json=payload)).headers["location"]

    def read_five_times() -> None:
        for _ in range(5):
            expect(200, partial(http.get, url))

    check(
        "100 reads by 20 threads",
        800,
        lambda: simultaneously([read_five_times] * 20),
        FEW_MEASUREMENTS,
    )
