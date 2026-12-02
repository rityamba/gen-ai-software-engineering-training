# Testing guide

This guide is for QA engineers who have not seen the code before. It covers the customer support ticket system: a REST API (`/tickets`, `/health`) with a web interface on the same address.

All commands run from the `homework-2` folder. From the repository root, start with:

```
cd homework-2
```

Counts in this guide were checked against the code on 2026-11-30.

---

## 1. Test pyramid

```mermaid
flowchart TB
    manual["Manual: 20 checks<br/>12 API and 8 UI<br/>section 5"]
    e2e["End-to-end and performance: 19 tests<br/>test_integration.py 13<br/>test_performance.py 6"]
    api["API and integration: 251 pytest tests<br/>test_ticket_api.py 103, test_import_xml.py 55<br/>test_import_csv.py 26, test_ui.py 25<br/>test_import_json.py 22, test_app.py 13<br/>test_demo.py 7<br/>plus 75 Postman requests"]
    unit["Unit and component: 386 tests<br/>pytest 255: test_categorization.py 168,<br/>test_ticket_model.py 79, test_store.py 8<br/>Vitest 131 in frontend/src"]
    manual --- e2e --- api --- unit
```

| Layer | Test files | Collected tests |
|---|---|---|
| Unit and component | `tests/test_categorization.py` (168), `tests/test_ticket_model.py` (79), `tests/test_store.py` (8), Vitest files in `frontend/src` (131) | 386 |
| API and integration | `tests/test_ticket_api.py` (103), `tests/test_import_xml.py` (55), `tests/test_import_csv.py` (26), `tests/test_ui.py` (25), `tests/test_import_json.py` (22), `tests/test_app.py` (13), `tests/test_demo.py` (7) | 251 |
| End-to-end and performance | `tests/test_integration.py` (13), `tests/test_performance.py` (6) | 19 |
| Manual | Section 5 of this guide (12 API checks, 8 UI checks) | 20 checks |

Totals:

- Automated: 386 + 251 + 19 = **656 tests**. This is 525 pytest tests plus 131 Vitest tests.
- Postman collection: 75 requests, run by the Postman CLI. They are not part of the pytest count.
- Pytest counts include parametrised cases, so one test function can be several tests. The counts come from `uv run pytest --collect-only -q`.

---

## 2. How to run

### Prerequisites

- Python 3.13 or newer, and `uv` (<https://docs.astral.sh/uv/>).
- Node.js with npm. The recorded figures in this guide used Node.js 26.11.1.
- Postman CLI, only for the collection run. The figures in this guide used version 1.73.0.

### Setup

```
uv sync
npm --prefix frontend ci
```

`uv sync` creates `.venv` from `uv.lock`. `npm --prefix frontend ci` installs the UI packages from `frontend/package-lock.json`.

### Run everything

```
uv run pytest --cov
npm --prefix frontend test
uv run ruff check .
uv run ruff format --check .
npm --prefix frontend run lint
```

Success looks like this:

- `uv run pytest --cov`: `525 passed`, total coverage `100%`, and the line `Required test coverage of 86.0% reached`.
- `npm --prefix frontend test`: `Test Files 4 passed (4)` and `Tests 131 passed (131)`, and the coverage gate passes.
- `uv run ruff check`: `All checks passed!`
- `uv run ruff format --check`: `... files already formatted`
- `npm --prefix frontend run lint`: no messages, exit code 0.

Every command must exit with code 0.

### Run one file or one test

```
uv run pytest tests/test_ticket_api.py
uv run pytest tests/test_ticket_api.py::test_create_returns_the_ticket_with_defaults
uv run pytest -k "xml and not dtd"
cd frontend
npx vitest run src/validation.test.js
npx vitest run -t "customer_id must not be blank"
cd ..
```

The two UI commands run inside the `frontend` folder, where the Vitest configuration is. The coverage gate applies to the full UI run, so use `npm --prefix frontend test` for that.

### Coverage

Backend: `uv run pytest --cov`. Branch coverage is on. The gate is `fail_under = 86` in `pyproject.toml`. Missing lines are printed in the report.

UI: `npm --prefix frontend test` runs Vitest with v8 coverage. The gate is 86% of lines (`frontend/vite.config.js`). The coverage report in `docs/coverage-report.md` lists the figures recorded on 2026-11-30: backend 100% lines and 100% branches, UI 100% lines and 97.5% branches.

### Lint and format

```
uv run ruff check .
uv run ruff format --check .
npm --prefix frontend run lint
```

To fix Python style issues, run `uv run ruff check --fix` and `uv run ruff format`. These commands change files.

### UI tests

```
npm --prefix frontend test
```

There are 131 tests in 4 files. Section 3 lists them.

### Postman collection with the Postman CLI

The collection calls a server on port 8000, so start one first. In a separate terminal:

```
uv run uvicorn ticket_system.app:create_app --factory --port 8000
```

Then run the collection:

```
postman collection run postman/support-tickets-api.postman_collection.json -e postman/local.postman_environment.json
```

The environment file sets `baseUrl` to `http://localhost:8000`.

Success looks like this: the summary table shows `requests 75` with `failed 0`, and `assertions 172` with `failed 0`. The command exits with code 0.

The message "Postman credentials are required for publishing run details" is information, not an error. The `--output` option needs `postman login`, so this guide does not use it.

The run creates tickets on the server. Stop and start the server again to get an empty store.

### Sample data demo

```
demo/run.sh
```

This script builds the UI, starts the server on port 8000, and loads the 100 sample tickets. Success ends with `Loaded 100 sample tickets into http://127.0.0.1:8000.` and the message `Open http://127.0.0.1:8000/ for the UI`. Press Ctrl+C to stop. Use `demo/run.sh --no-seed` to start with an empty store.

`tests/test_demo.py` sends every request in `demo/sample-requests.http` and checks the expected answer, so the pytest run covers that file.

### Benchmarks

```
uv run pytest tests/test_performance.py --no-cov -rP
uv run pytest tests/test_performance.py --cov -rP
```

The first command runs with coverage off, the second with coverage on. `-rP` prints one line per benchmark: `<name>: median <x> ms, threshold <y> ms`. Success is `6 passed`. Section 6 gives the medians.

---

## 3. Test files

### Backend (pytest)

| File | Layer | Tests | What it checks |
|---|---|---|---|
| `tests/conftest.py` | Shared | — | Shared fixtures: a fake clock, the app, a test client, a server on a real port, and upload helpers. It is not a test file. |
| `tests/test_ticket_model.py` | Unit | 79 | Ticket fields: defaults, required fields, length limits at and beyond the limit, email rules (valid and invalid lists), allowed values, blank text, Unicode, unknown fields, and that a stored ticket cannot change. |
| `tests/test_store.py` | Unit | 8 | In-memory store: newest first, an update keeps the position, unknown id, a failed change keeps the ticket, simultaneous updates lose nothing, and separate stores are independent. |
| `tests/test_categorization.py` | Unit | 168 | Keyword classifier, mostly without HTTP; the endpoint, the manual override and the decision log over HTTP. Rules: every category and priority keyword, bug report rules, ties, the highest priority wins, word boundaries, apostrophes, confidence, and the reasoning text. |
| `tests/test_ticket_api.py` | API | 103 | Ticket endpoints over HTTP: create, all validation errors in one answer, get, list, filters, update, delete, 400, 404 and 405 answers, import limits (415 and 413 at 5 MB), and the OpenAPI document. |
| `tests/test_app.py` | API | 13 | Application basics: `/health`, 404 for unknown routes, 405 with the `Allow` header, the error format, hidden internal errors, configuration, and log output. |
| `tests/test_import_csv.py` | API | 26 | CSV import: sample file, all columns, BOM and line endings, quoted cells, header errors, extra and missing cells, malformed files, and the record limit. |
| `tests/test_import_json.py` | API | 22 | JSON import: sample file, mixed records, items that are not objects, null and blank text, invalid Unicode, wrong structure, and the record limit. |
| `tests/test_import_xml.py` | API | 55 | XML import: sample file, nested fields, comments and CDATA, DTD and entities rejected, encodings, namespaces rejected, nesting limit, and the record limit. |
| `tests/test_ui.py` | API | 25 | Serving the built UI: the root page, assets with cache headers, 404 and 405 with and without a build. |
| `tests/test_demo.py` | API | 7 | The seed script loads 100 classified tickets and reports whether the service is up. Every request in `demo/sample-requests.http` gives the expected answer. |
| `tests/test_integration.py` | End-to-end | 13 | Full flows in process: a complete ticket lifecycle, bulk import with classification, combined filters. On a real port: 20 or more simultaneous creates, simultaneous updates and deletes, and reads during an import. |
| `tests/test_performance.py` | Performance | 6 | Six timing benchmarks with thresholds. See section 6. |

### UI (Vitest)

| File | Tests | What it checks |
|---|---|---|
| `frontend/src/App.test.jsx` | 48 | Screens with a mocked API: the list (loading, failure, filters, steps of 100, text shown as text), details (fields, override, classify, delete after confirmation), the form (checks before sending, server problems at their fields, offline, unsaved changes), import (summary, failed records, broken file), and keyboard use and labels. |
| `frontend/src/api/client.test.js` | 14 | The HTTP client: requests and error answers. |
| `frontend/src/validation.test.js` | 64 | Client-side form checks: required fields, blank text, email, and lengths. |
| `frontend/src/ticketForm.test.js` | 5 | The body sent for create and for update. |

`frontend/src/test/` holds setup and helper files. They are not tests.

---

## 4. Sample test data

### Sample files

| File | Records | Used for |
|---|---|---|
| `tests/fixtures/sample_tickets.csv` | 50 | Main CSV import tests and the demo. |
| `tests/fixtures/sample_tickets.json` | 20 | Main JSON import tests and the demo. |
| `tests/fixtures/sample_tickets.xml` | 30 | Main XML import tests and the demo. |
| `tests/fixtures/email_cases.json` | 7 valid and 24 invalid email strings | Email rules in `test_ticket_model.py` and `frontend/src/validation.test.js`. |

`demo/seed.py` imports the three sample files with classification. The total is 100 tickets.

### Invalid files: `tests/fixtures/invalid/`

This folder has 20 files. Each one is rejected or partly rejected for the reason below. The HTTP status is the answer to `POST /tickets/import`.

| File | Status | Records | Why it fails |
|---|---|---|---|
| `declared_latin1.xml` | 400 | 1 (empty) | The XML declares ISO-8859-1. Only UTF-8 or no encoding is allowed. |
| `empty.csv` | 400 | 0 | The file is empty. Answer: "The file has no records". |
| `empty_array.json` | 400 | 0 | The JSON array is empty. |
| `entity_expansion.xml` | 400 | 1 | It has a DTD with nested entities. A DTD is not allowed. |
| `external_entity.xml` | 400 | 1 | It has a DTD with an external entity that reads a local file. A DTD is not allowed. |
| `header_only.csv` | 400 | 0 | Only the header row is present. |
| `missing_column.csv` | 400 | 1 | The column `customer_email` is missing from the header. |
| `mixed_records.csv` | 200 | 4 | Records 2 and 4 fail. Record 2 has an invalid email and a short description. Record 4 has an invalid `source` and an invalid `priority`. Two records are imported. |
| `mixed_records.json` | 200 | 4 | The same four records and the same two failures as the CSV file. |
| `mixed_records.xml` | 200 | 4 | The same four records and the same two failures as the CSV file. |
| `nan.json` | 400 | 1 | It contains `NaN`, which is not a valid JSON number. |
| `no_records.xml` | 400 | 0 | The root element has no `ticket` elements. |
| `not_an_array.json` | 400 | 0 | The JSON value is an object, not an array. |
| `not_utf8.csv` | 400 | 1 | The bytes are not valid UTF-8. |
| `truncated.json` | 400 | 0 complete | The file stops in the middle of an object. Malformed JSON at line 3. |
| `truncated.xml` | 400 | 0 complete | The file stops in the middle of an element. No element found. |
| `unclosed_quote.csv` | 400 | 1 | A quoted cell is never closed. |
| `unknown_column.csv` | 400 | 1 | The column `colour` is not part of the schema. |
| `unsupported.txt` | 415 | 0 | The extension `.txt` is not supported. Use `.csv`, `.json` or `.xml`. |
| `wrong_root.xml` | 400 | 1 | The root element is `<requests>`. It must be `<tickets>`. |

A file that is rejected stores nothing. A file with some bad records answers 200, stores the good records, and lists the bad ones.

---

## 5. Manual testing checklist

Tick each box when the check passes. Use the running service from `demo/run.sh`, which loads the 100 sample tickets.

### 5.1 API checks

Use `curl` or the REST Client extension with `demo/sample-requests.http`. The base address is `http://127.0.0.1:8000`.

- [ ] **A1. Health.** Steps: `curl -s http://127.0.0.1:8000/health`. Expected: status 200 and `{"status":"ok"}`.
- [ ] **A2. Create with required fields only.** Steps: `POST /tickets` with `customer_id`, `customer_email`, `customer_name`, `subject` and `description`. Expected: status 201. `category` is `other`, `priority` is `medium`, `status` is `new`, and `id` and `created_at` are set.
- [ ] **A3. Create with an empty body.** Steps: `POST /tickets` with `{}`. Expected: status 400 with `error` "Validation failed". There is one detail for each of the five required fields, each with the message "Field required". No ticket is created.
- [ ] **A4. Auto-classify.** Steps: create a ticket with subject "Refund asap" and description "I want a refund for the last invoice, please.", then `POST /tickets/{id}/auto-classify`. Expected: status 200 with `category` "billing_question", `priority` "high", `confidence` 0.65, and `keywords_found` containing "invoice", "refund" and "asap". A `GET` of the ticket shows the same category.
- [ ] **A5. Unknown filter value.** Steps: `GET /tickets?category=bogus`. Expected: status 400. The detail names `category` and lists the allowed values.
- [ ] **A6. Unknown ticket.** Steps: `GET /tickets/00000000-0000-0000-0000-000000000000`. Expected: status 404 and `{"error":"Ticket not found"}`.
- [ ] **A7. Delete twice.** Steps: `DELETE /tickets/{id}`, then the same request again. Expected: the first answer is 204, the second is 404.
- [ ] **A8. Resolution time.** Steps: create a ticket with `status` "resolved", then one with `status` "new". Expected: the resolved ticket has `resolved_at` set. The new ticket has `resolved_at` null.
- [ ] **A9. Billing and urgent filter.** Steps: `GET /tickets?category=billing_question&priority=urgent` on the sample data. Expected: 0 tickets, because none of the 100 sample tickets matches after import with classification. Then create a ticket with `category` "billing_question" and `priority` "urgent" and repeat the `GET`. Expected: 1 ticket. Delete the test ticket afterwards.
- [ ] **A10. Import limits.** Steps: `POST /tickets/import` with a `.txt` file, then with a `.csv` file of 5 MB plus 1 byte. Expected: the `.txt` file gives 415 with "Unsupported format: use a .csv, .json or .xml file". The large file gives 413 with "Too large: the limit is 5 MB".
- [ ] **A11. Postman collection.** Steps: run the collection as in section 2. Expected: 75 requests, 0 failed, 172 assertions, 0 failed.
- [ ] **A12. Sample requests.** Steps: restart `demo/run.sh`, because the checks above left tickets behind and requests 2 and 3 count the 100 sample tickets. Then open `demo/sample-requests.http` in the REST Client and send the 17 requests from top to bottom. Expected: each answer matches its `Expected` line.

### 5.2 UI checks

Open `http://127.0.0.1:8000/` in a browser. Repeat each check at the two widths listed in [ui-checklist.md](ui-checklist.md), which also holds the 15 detailed rows. The row numbers are given in brackets.

- [ ] **U1. Create with automatic classification.** Steps: create a ticket with the subject "Refund asap" and the description from A4, leave category and priority unset, tick "Classify automatically", and save. Expected: details show "Billing question", "High", confidence 65% and the reasoning, with the label "Automatic". [rows 1, 4]
- [ ] **U2. Manual override.** Steps: edit the ticket, set the category to "Account access", and save. Expected: the category is "Account access" with the label "Manual". The suggestion "Billing question" is still shown. [row 2]
- [ ] **U3. Status and resolution time.** Steps: edit the ticket, set the status to "In progress", then "Resolved", then "New". Expected: the field "Resolved" shows "Not yet", then a time, then "Not yet" again. [row 3]
- [ ] **U4. Import with bad records.** Steps: import a JSON file of 10 records in which records 3 and 7 have a bad email. Expected: the summary shows 10 total, 8 successful and 2 failed, with records 3 and 7 and their reasons. Then show all tickets. Expected: 8 more tickets than before. [rows 5, 6]
- [ ] **U5. Broken import file.** Steps: import `tests/fixtures/invalid/truncated.xml`. Expected: the page says "Nothing was imported" and gives the reason. No ticket is added. [row 7]
- [ ] **U6. Filters.** Steps: create a ticket with the category "Billing question" and the priority "Urgent" (no sample ticket has both), then filter by both. Expected: only tickets that match both are shown. Then choose a combination with no matches. Expected: "No tickets match these filters." with a "Clear filters" button. [rows 8, 9]
- [ ] **U7. Form checks.** Steps: submit a form with the email "bad" and the description "short". Expected: a message appears at each field, no request is sent, and the first invalid field has the focus. [row 10]
- [ ] **U8. Offline and delete.** Steps: go offline and submit a valid form. Expected: "Cannot reach the server" is visible and the typed text is kept. Then delete a ticket and press Escape. Expected: the dialog closes, the ticket stays, and the Delete button has the focus. Delete it again and confirm. Expected: "Ticket deleted." and the ticket is gone. [rows 11, 12, 13]

---

## 6. Performance benchmarks

Measured on 2026-11-30 on the machine below; the same figures are in the [technical plan](technical-implementation-plan.md), section 10.

| Benchmark | Measurements | Median, coverage on | Median, coverage off | Threshold |
|---|---|---|---|---|
| Create one ticket over HTTP | 20 | 1.0 ms | 0.7 ms | 5 ms |
| Classify one 2000-character ticket (in process) | 20 | 1.5 ms | 1.5 ms | 8 ms |
| Import 1000 CSV records with classification | 5 | 157 ms | 104 ms | 800 ms |
| Import the largest CSV file (10,000 records, almost 5 MB) with classification | 3 | 3.9 s | 3.4 s | 20 s |
| List 1000 tickets with two filters (100 matches) | 20 | 2.6 ms | 1.3 ms | 15 ms |
| 100 reads by 20 threads | 5 | 150 ms | 95 ms | 800 ms |

**Machine:** Apple M2 Max, 12 CPU cores, 32 GB memory, macOS 14, Python 3.13.13.

**How the thresholds were chosen:** Each benchmark runs one warm-up call, then the number of measurements in the table, and compares the median with the threshold. The number of measurements is lower for the slow benchmarks so the run stays short. The thresholds are about 5 times the median with coverage on. The test fails when the median is above the threshold.

**What the benchmarks do not prove:**

- They do not prove production speed or capacity. They run on one laptop with no network between client and server.
- They do not prove correctness. They only measure time.
- They only catch large slowdowns. A slowdown of up to about 5 times passes for most rows.
- Medians vary between runs, especially if other programs are running.
- The classification benchmark runs in process and does not use HTTP. The other benchmarks use HTTP to a server on a real port, started by the test.
- The thread benchmark is a small check: 20 threads, 100 reads of one ticket. It is not a load test.

---

## 7. Troubleshooting

**Port 8000 is already in use.** `demo/run.sh` prints "Port 8000 is already in use" and stops. Find the process with `lsof -nP -iTCP:8000 -sTCP:LISTEN`, then stop it. Or start on another port: `PORT=8100 demo/run.sh`. For the manual uvicorn command, use `--port 8100`. For the Postman CLI, add `--env-var baseUrl=http://127.0.0.1:8100`. Pytest does not use port 8000. Its servers take a free port.

**The UI page does not load (missing frontend build).** `GET /health` works, but `GET /` returns 404 with `{"error":"Not Found"}`. The build folder `frontend/dist` is missing. Run `npm --prefix frontend ci` and then `npm --prefix frontend run build`. `demo/run.sh` also builds the UI. The tests in `tests/test_ui.py` do not need the build.

**The machine is slow.** The first `uv sync` and `npm --prefix frontend ci` can take several minutes. The benchmarks and the concurrency tests depend on timing. Close other heavy programs and run again. If one benchmark fails, run it alone:

```
uv run pytest tests/test_performance.py::test_import_the_largest_file_with_classification --no-cov -rP
```

Compare the median with section 6. Do not raise a threshold without writing down the new median and the machine.

**Python version error.** The project needs Python 3.13 or newer. Run `uv sync` again after installing it, or let `uv` install it.

**A one-time warning in the pytest output.** The line `StarletteDeprecationWarning` is about the test client library. It does not affect the results.
