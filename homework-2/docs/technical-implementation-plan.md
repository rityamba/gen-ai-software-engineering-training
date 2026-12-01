# Technical Implementation Plan — Intelligent Customer Support System

| | |
|---|---|
| **Document type** | Technical Implementation Plan (HOW we build it) |
| **Implements** | [product-execution-plan.md](product-execution-plan.md): FR-1 to FR-10, decisions Dx, phases 0–7 |
| **Requirements source** | [TASKS.md](../TASKS.md) |
| **Status** | Architecture reviewed on 2026-11-29. AD-4, AD-6, AD-7, AD-8, AD-10 and the benchmark thresholds were accepted in that review with changes, which are included here. |

References: **FR-x** functional requirement, **Dx** product decision, **AD-x** architecture decision, **Tx.y** task. **Confirmed** = agreed; **Accepted** = accepted in the plan review.

---

## 1. Stack and commands

| Layer | Choice | Why |
|---|---|---|
| Runtime | Python 3.13, managed by uv | Lockfile and one-command setup |
| API | FastAPI, Pydantic v2, uvicorn | AD-1 |
| File upload | python-multipart | Required by FastAPI for multipart |
| XML | defusedxml | AD-6 |
| Email validation | email-validator | Called directly: Pydantic's `EmailStr` drops display names and changes the domain's case (D30) |
| UI | React, Vite, plain CSS | AD-2 |
| Tests | pytest, pytest-cov, FastAPI TestClient with httpx; Vitest and Testing Library for the UI | AD-9 |
| Lint and format | ruff; ESLint for the UI | One tool for Python |

Run from `homework-2/`:

| Purpose | Command |
|---|---|
| Install | `uv sync` |
| Run the API | `uv run uvicorn ticket_system.app:create_app --factory --port 8000` |
| Tests with coverage | `uv run pytest --cov` |
| Lint | `uv run ruff check .` |
| Format check | `uv run ruff format --check .` |
| UI install, dev (Phase 4+) | `npm --prefix frontend ci`, `npm --prefix frontend run dev` |
| UI tests, lint, build (Phase 4+) | `npm --prefix frontend test`, `npm --prefix frontend run lint`, `npm --prefix frontend run build` |
| Everything with sample data (Phase 5+) | `demo/run.sh` |

Postman (from Phase 1): `postman/support-tickets-api.postman_collection.json`, `postman/local.postman_environment.json`.

---

## 2. Architecture

```
Browser (React)
   │  same origin, JSON / multipart
   ▼
FastAPI app ── error handlers (errors.py)
   ├─ routes/      HTTP only
   │     ▼
   ├─ services/    tickets, importer, classifier
   │     ▼
   ├─ parsers/     csv, json, xml → raw records
   └─ store.py     in-memory, one lock
```

Dependencies point one way: routes → services → parsers / store. Services, parsers and the store never import FastAPI.

| Layer | Responsibility | Must not |
|---|---|---|
| Routes | HTTP in and out, status codes | Contain business rules |
| Services | Defaults, dates, override rules, import summary, classification | Know about requests and responses |
| Parsers | Bytes → list of raw records, or a parse error | Validate tickets |
| Models | Validation rules (FR-5) | Read the store |
| Store | Hold tickets; atomic operations | Contain business rules |

---

## 3. Structure

```
homework-2/
├── pyproject.toml, uv.lock
├── src/ticket_system/
│   ├── app.py              # create_app()
│   ├── config.py           # the only module that reads environment variables
│   ├── details.py          # error details, shared by handlers and import
│   ├── errors.py           # error contract and handlers
│   ├── openapi.py          # documents 400 instead of 422
│   ├── logs.py             # log handler on stderr
│   ├── limits.py           # request body limit (middleware)
│   ├── models.py           # enums, TicketCreate, TicketUpdate, Ticket, Suggestion, Classification
│   ├── store.py            # TicketStore
│   ├── routes/             # health.py, tickets.py, imports.py, query.py (strict parameters), ui.py
│   ├── services/           # tickets.py, importer.py, classifier.py, keywords.py, decisions.py
│   └── parsers/            # base.py (ParseError), csv_parser.py, json_parser.py, xml_parser.py
├── frontend/               # Vite project; dist/ is the build (not in git)
│   └── src/
│       ├── App.jsx         # views, filters, notices, unsaved changes
│       ├── api/client.js   # the only module that calls fetch
│       ├── validation.js   # rules matching FR-5; shares email cases with pytest
│       ├── ticketForm.js   # ticket ↔ form values ↔ request body
│       ├── hooks.js        # loading data
│       ├── options.js      # enum values and labels
│       ├── components/     # TicketList, Filters, TicketForm, TicketDetails, ImportPanel,
│       │                   # ClassificationResult, Notification and shared parts
│       └── test/           # Vitest setup and API stub; tests are next to the code
├── tests/
│   ├── conftest.py         # app, client and payload fixtures
│   ├── test_app.py         # Phase 0
│   ├── test_store.py       # store order and locking
│   ├── test_ui.py          # serving the build
│   ├── test_demo.py        # the demo
│   ├── test_*.py           # the 8 files named in TASKS.md
│   └── fixtures/           # sample_tickets.{csv,json,xml}, invalid/,
│                           # email_cases.json (also read by Vitest)
├── demo/                   # run.sh, seed.py, sample-requests.http
├── postman/
└── docs/                   # plans, ui-checklist.md (manual UI checks), coverage-report.md,
                            # memory notes
```

---

## 4. Data design

### 4.1 Models
| Model | Purpose | Notes |
|---|---|---|
| `TicketCreate` | Body of create and of each imported record | `extra="forbid"`, strings stripped, Unicode checked |
| `TicketUpdate` | Body of update | As above; category, priority and status required (D15) |
| `Ticket` | Stored and returned | Deeply frozen: nested models frozen, `tags` a tuple; adds server-owned fields |
| `Suggestion` | Result of the classifier and body of §5.2 | |
| `Classification` | Nested in `Ticket`, nullable | See below |

`Classification`: `category`, `priority`, `confidence` (0–1), `reasoning`, `keywords_found`, `source` (`auto` / `manual`), `classified_at`, `overridden_at`. It records the suggestion; the values in force are `Ticket.category` and `Ticket.priority` (D26).

| State | `classification` |
|---|---|
| Never classified | `null` |
| Classified | Suggestion, `source: auto`, `overridden_at: null` |
| Classified on creation or import with client values | Same; the ticket keeps the client's values, which may differ |
| Overridden by `PUT` | Suggestion and `classified_at` kept; `source: manual`, `overridden_at` set |
| Category or priority changed by `PUT`, never classified | `category`, `priority`, `classified_at` null; confidence 0; reasoning "Set manually"; no keywords; `source: manual`, `overridden_at` set |
| Explicitly classified again | New suggestion, applied; `source: auto`, `overridden_at: null` |

Whether the client supplied category or priority (FR-7.6) is read from Pydantic's `model_fields_set`, so an explicit `other` is respected.

### 4.2 Storage
`TicketStore`: a dict by id and one `threading.RLock`. Operations: `add`, `add_many`, `get`, `list`, `update(id, fn)`, `delete`. Tickets are frozen, so readers never see a half-changed one. `update` runs `fn` under the lock, so a read-modify-write cannot lose another change. Classification runs inside `update`, so it always reads the text it is stored with. A new `updated_at` is `max(now, previous + 1 µs)`. Each `create_app()` has its own store on `app.state`, so tests are isolated.

Order: `created_at` descending, then insertion order descending. Times are UTC with an injectable clock.

---

## 5. API contracts

JSON unless stated. Times are ISO 8601 UTC.

| Method and path | Success | Errors | Requirements |
|---|---|---|---|
| `GET /health` | 200 `{"status":"ok"}` | — | FR-10.1 |
| `POST /tickets?auto_classify=` | 201, `Location`, ticket | 400 | FR-1, FR-5 |
| `GET /tickets` | 200, array | 400 | FR-2 |
| `GET /tickets/{id}` | 200, ticket | 404 | FR-2.4 |
| `PUT /tickets/{id}` | 200, ticket | 400, 404 | FR-3 |
| `DELETE /tickets/{id}` | 204 | 404 | FR-4 |
| `POST /tickets/import?auto_classify=` | 200, summary | 400, 413, 415 | FR-6 |
| `POST /tickets/{id}/auto-classify` | 200, result | 404 | FR-7 |

`auto_classify` is a boolean, default `false`. The path id is taken as text, so a malformed id is 404 rather than a validation error (D14). Unknown query parameters on `GET /tickets` are rejected by a Pydantic query model with `extra="forbid"`; repeats are checked explicitly (`routes/query.py`). The same holds for creation and import (D37), where a repeat is reported before the body, and a problem of the upload before any other problem of the query.

### 5.1 Import
Multipart, one part named `file`.

```json
{
  "total": 10,
  "successful": 8,
  "failed": 2,
  "errors": [
    { "record": 3, "details": [{ "field": "customer_email", "message": "..." }] }
  ]
}
```

| Case | Status |
|---|---|
| Processed, whatever the counts | 200 |
| Malformed, no records, more than 10,000 records or 100,000 problems, not UTF-8 | 400, `details[].field` = `file` |
| Body that is not multipart, broken multipart, or anything but exactly one named file in `file` | 400, `details[].field` = `file` |
| File over 5 × 1024² bytes (checked first) | 413 |
| Extension not `.csv`, `.json` or `.xml`, in any case | 415 |

Multipart bodies are read before the endpoint runs, so a check there cannot stop an upload. ASGI middleware in `limits.py` counts body bytes for every request, with or without `Content-Length`, and answers 413 above the file limit plus 64 KiB for multipart framing. The endpoint then checks the exact file size.

### 5.2 Classification result
```json
{
  "category": "account_access",
  "priority": "urgent",
  "confidence": 0.65,
  "reasoning": "Category account_access: matched \"login\", \"password\". Priority urgent: matched \"can't access\".",
  "keywords_found": ["login", "password", "can't access"]
}
```

### 5.3 Errors
```json
{ "error": "Validation failed", "details": [{ "field": "subject", "message": "..." }] }
```
`details` appears only on validation errors. Messages do not repeat the value of a field; `field` can contain an unknown key the client sent. The email message is rewritten to a fixed text, because the library's own names characters from the input.

| Case | Status | `error` |
|---|---|---|
| Invalid body, query or file | 400 | `Validation failed` |
| Malformed JSON (syntax, encoding, nesting, oversized number) | 400 | `Validation failed`, field `body` |
| Unknown ticket | 404 | `Ticket not found` |
| Unknown route / wrong method | 404 / 405 | `Not Found` / `Method Not Allowed`; `Allow` lists every method of the path |
| File too large / unsupported | 413 / 415 | Specific message |
| Unexpected | 500 | `Internal server error` |

Order: an invalid body is reported before an unknown id (D28). Because of FR-1.2 and FR-5.6, a `GET` response cannot be sent back unchanged in a `PUT` or imported: server-owned fields are rejected by name.

FastAPI's generated OpenAPI describes 422 responses; it is changed to document the 400 contract (T1.7).

---

## 6. File formats

All files are UTF-8, with or without BOM; this is checked before parsing.

| Format | Shape |
|---|---|
| CSV | Header row with ticket field names. `tags` separated by `;`, empty pieces skipped. Metadata in columns `source`, `browser`, `device_type`. Blank cells count as not supplied; blank lines are skipped. Spaces around column names are ignored. |
| JSON | An array of tickets |
| XML | `<tickets><ticket>…</ticket></tickets>`; fields as elements, `<tags><tag>…</tag></tags>`, `<metadata><source>…</source></metadata>`. Blank elements count as not supplied. |

A CSV row with more cells than the header is a failed record, not a failed file; missing cells count as not supplied. A JSON element or XML child that is not a ticket is a failed record, and so is an XML ticket with a repeated field, an attribute, stray text or an unexpected nested element (D33). The problems of its other fields are reported too. A problem with the record as a whole has the field `record`; other fields have the names of the API, so a bad CSV `source` is `metadata.source`. Each parser turns every failure below into `ParseError` (400), and there is a test for each:

| Parser | Settings | Failures |
|---|---|---|
| CSV | `strict=True`; header checked (FR-6.9) | `csv.Error` (including an unclosed quote and an oversized field), missing, unknown or duplicate columns, over 10,000 records |
| JSON | `parse_constant` rejects `NaN` and `Infinity` | `ValueError` (covers `JSONDecodeError` and oversized integers), `RecursionError`, top level not an array, over 10,000 records |
| XML | `forbid_dtd=True`; a declared encoding other than UTF-8 is rejected | `ParseError`, `DefusedXmlException`, `LookupError`, `ValueError`, wrong root element, attributes or text in the root, over 100 levels, over 10,000 records, a namespace (its URI would be copied into every name) |

---

## 7. Classification algorithm

### 7.1 Keywords
A key counts once however many of its variants appear.

| Group | Key (variants) |
|---|---|
| `account_access` | login (log in, logging in, sign in) · password (passwords) · 2fa (two-factor, two factor) · locked out (account locked) · account access (access my account) |
| `billing_question` | payment (payments, paid) · invoice (invoices) · refund (refunds, refunded) · charge (charges, charged) · billing (bill, billed) · subscription (subscriptions) |
| `technical_issue` | error (errors) · crash (crashes, crashed, crashing) · bug (bugs) · defect (defects) · not working (doesn't work, does not work, stopped working) · broken · timeout (timeouts, timed out) · freeze (freezes, frozen) |
| `feature_request` | feature request (new feature) · enhancement (enhancements) · suggestion (suggestions, suggest) · please add (add support for) · would be nice (would be great) |
| Reproduction signs | steps to reproduce (reproduction steps, how to reproduce) · expected result (expected behavior, expected behaviour) · actual result (actual behavior, actual behaviour) · reproducible (can be reproduced) |
| `urgent` | can't access (cannot access, can not access) · critical · production down · security |
| `high` | important · blocking · asap |
| `low` | minor · cosmetic · suggestion (suggestions) |

### 7.2 Steps
1. For subject and description separately: lower-case, convert curly apostrophes, collapse whitespace, match whole words: no letter, digit or underscore next to the keyword (D38). Unite the two sets of keys; a phrase never spans both fields.
2. **Category:** count keys per category. `bug_report` competes only with at least one `technical_issue` key **and** one reproduction sign; it then counts both, and `technical_issue` no longer competes. Most keys wins; a tie goes to the first of `account_access`, `billing_question`, `bug_report`, `technical_issue`, `feature_request`. None: `other`.
3. **Priority:** the highest of `urgent`, `high`, `low` with a key; otherwise `medium`.
4. **Confidence:** `min(0.95, 0.5 + 0.15 × (n − 1)) × (n / t)`, rounded to 2 decimals, where `n` is the winner's keys and `t` the keys of all competing categories; 0 if `n` is 0.
5. **Reasoning:** one sentence for the category and one for the priority, naming the keys.
6. **`keywords_found`:** every key found, including those of losing categories and priorities and the reproduction signs; canonical form, no duplicates, in the order of the table in 7.1.

The lists live only in `services/keywords.py`, variants included. The classifier is a pure function. Negation ("not critical") is not understood.

---

## 8. Frontend

- State lives in `App` and hooks; no state library and no router (views are component state).
- `api/client.js` turns every failure, including an unreachable server, into one error shape.
- `validation.js` mirrors FR-5; the server remains the authority, and its field errors are shown next to the fields.
- The server counts characters, not UTF-16 units, and trims Unicode white space; `validation.js` does the same. It must never be stricter than the server: details of international domains are left to the server. Size and extension of an import file are checked before the upload, because a 413 sent during an upload can reach the browser as a broken connection.
- The email field is a text field: browsers rewrite the domain typed into `type="email"` (D30).
- The answer to an outdated request is ignored. A save or delete that ends after the agent has left the view is reported, but does not change the view. A failed write warns that it may have been completed.
- A notice stays in sight while scrolling; a new view gets the focus; dialogs are native `<dialog>`s.
- `GET /` returns `index.html` (`no-cache`) and `GET /assets/…` the built files (`immutable`; their names contain a hash), as plain routes in `routes/ui.py`. Nothing is mounted at `/`: that would turn 405 into 404, unknown `POST`s into 405, and report a wrong `Allow`. If `frontend/dist` is missing at start-up, the API still works and `/` is an unknown route. Development uses a Vite proxy for `/tickets` and `/health` (AD-5).
- Layout: a table on wide screens, cards below 640 px.
- A create form sends category and priority only if chosen, `metadata.source: web_form`, and an `auto_classify` checkbox. An edit form keeps the existing source and never sends server-owned fields.
- React escapes all ticket text; no raw HTML is inserted.

---

## 9. Security and logging

| Risk | Control |
|---|---|
| XML entity attacks | defusedxml, DTDs forbidden (AD-6) |
| Oversized request | Body limit in middleware for every request, exact file check (§5.1) |
| Hostile JSON or XML | §6; limits on records (D32), tags and fields (D35), problems (D36) |
| Script injection | React escaping; JSON responses |
| Unknown or server-owned fields | `extra="forbid"` |
| Personal data in logs | Log ticket id, categories, priority, confidence, source and keywords; never email, name, subject or description |
| Internal details in errors | Generic 500; stack trace only in the server log |

No authentication or rate limiting: documented as limitations.

Uvicorn adds no handler for application loggers, so `logs.py` adds one `StreamHandler` on stderr to `ticket_system`, once per process. The decision logger stays at INFO whatever `LOG_LEVEL` is, so decisions are never lost. Every classification (on request, creation or import) and every override (FR-7.8) is one line, written after the change is stored. Values a client supplies on creation are not a decision of their own.

---

## 10. Testing

| File | Minimum | Covers |
|---|---|---|
| `test_ticket_api` | 11 | FR-1–FR-4, FR-9 over HTTP; import statuses 413 and 415, limit and limit + 1 |
| `test_ticket_model` | 9 | FR-5, boundaries, defaults |
| `test_import_csv` | 6 | Sample file, mixed rows, BOM, encoding, extra and missing cells, header errors, unclosed quote, empty |
| `test_import_json` | 5 | Sample file, malformed, non-object element, nesting, huge number, `NaN`, empty |
| `test_import_xml` | 5 | Sample file, malformed, DTD and entities, other encodings, nested fields, empty |
| `test_categorization` | 10 | FR-7 |
| `test_integration` | 5 | Lifecycle, import with classification, 20+ simultaneous creates, simultaneous updates of one ticket, classification against update, combined filters |
| `test_performance` | 5 | Thresholds below |
| `test_demo` | — | The seed script; every request of `demo/sample-requests.http` against its expected answer |
| `test_app` | — | Phase 0 |
| `test_ui` | — | Serving the build: 404, 405 and `Allow` with and without it |

Coverage gates: backend `fail_under = 86`, branches included; UI 86% of lines in Vitest. A store test with a delay inside `fn` must fail without the lock. Concurrency tests use threads with an HTTP client against the app on a real port; delays inside the store and the classifier make a missing lock show itself.

| Benchmark | Median, coverage on | Coverage off | Threshold |
|---|---|---|---|
| Create one ticket | 1.0 ms | 0.7 ms | 5 ms |
| Classify one 2000-character ticket | 1.5 ms | 1.5 ms | 8 ms |
| Import 1000 CSV records, with classification | 157 ms | 104 ms | 800 ms |
| Import the largest CSV file (10,000 records, almost 5 MB), with classification | 3.9 s | 3.4 s | 20 s |
| List 1000 tickets with two filters, 100 matches | 2.6 ms | 1.3 ms | 15 ms |
| 100 reads by 20 threads | 150 ms | 95 ms | 800 ms |

Each benchmark warms up and compares the median of 20 measurements (5 for the import of 1000 records and for threads, 3 for the largest import). Thresholds are about 5 times the median with coverage on, measured on 2026-11-30 on an Apple M2 Max with 12 cores and 32 GB, macOS 14, Python 3.13.13. They catch large regressions only. All but the classification go over HTTP to a server on a real port, in the process of the tests. `uv run pytest tests/test_performance.py --no-cov -rP` prints the current medians.

---

## 11. Architecture decisions

### AD-1 FastAPI — Confirmed
- **Why:** chosen by the product owner.
- **Trade-offs:** validation and OpenAPI come built in; its 422 format must be overridden; less reuse of homework-1 code.

### AD-2 React + Vite — Confirmed
- **Why:** chosen by the product owner. Forms, filters and result panels are stateful.
- **Trade-offs:** a build step and a second toolchain.

### AD-3 In-memory store with one lock — Confirmed (D1)
- **Why:** FastAPI runs synchronous endpoints in a thread pool, so shared state needs protection.
- **Alternatives:** SQLite (not needed); a lock per ticket (more code, no benefit at this size).
- **Trade-offs:** one server process only; several workers would each have their own data. Last write wins (D29).

### AD-4 Synchronous endpoints — Accepted
- **Why:** service work does not block the event loop. Multipart reading and body validation still run in the loop, and threads share the CPU, so this does not make requests independent of each other.

### AD-5 One origin for UI and API — Confirmed (D10)
- **Alternatives:** two servers with CORS. More configuration and one more thing to start.

### AD-6 defusedxml with `forbid_dtd=True` — Accepted
- **Why:** the standard parser expands entities, so a small file can exhaust memory. The package accepts DTDs unless told otherwise.
- **Trade-offs:** one dependency.

### AD-7 Parsers return raw records; models validate — Accepted
- **Why:** one set of rules for API and import (FR-6.2).
- **Boundary:** a problem with the file's structure is a `ParseError`; a problem with one record is a record error. A parser yields, per record, raw data, or a record error (extra cells, not an object), which for XML also carries the fields that could be read.

### AD-8 Keyword rules as data — Accepted
- **Why:** rules change without touching the algorithm, and tests iterate over them.

### AD-9 pytest with the file names from TASKS.md — Confirmed

### AD-10 Validation as 400 with one error shape — Accepted (implements D2)
- **Why:** the same contract as homework-1. Pydantic messages are used without the input value, except the email message (§5.3).

---

## 12. Tasks

| Task | Description | Delivers | Depends on |
|---|---|---|---|
| **Phase 0** ||||
| T0.1 | `pyproject.toml`, lockfile, `.gitignore` | Tooling | — |
| T0.2 | `config.py`, `app.py`, `GET /health` | FR-10.1 | T0.1 |
| T0.3 | `errors.py` and tests | FR-9.2, FR-9.3 | T0.2 |
| T0.4 | `logs.py`: handler on stderr, tested in a separate process | FR-7.10 groundwork | T0.2 |
| **Phase 1** ||||
| T1.1 | Enums and models | FR-1, FR-5 | T0.3 |
| T1.2 | `TicketStore` | AD-3 | T1.1 |
| T1.3 | Ticket service: defaults, dates, resolution time | FR-1, FR-3 | T1.2 |
| T1.4 | Create, read, update, delete routes | FR-1–FR-4 | T1.3 |
| T1.5 | List and filters | FR-2 | T1.3 |
| T1.6 | `test_ticket_model`, `test_ticket_api`, including the resolution time on creation, server-owned fields by name and `resolved_at` | Acceptance | T1.4, T1.5 |
| T1.7 | OpenAPI documents 400 instead of 422 | §5.3 | T1.4 |
| T1.8 | Postman collection and environment | Tooling | T1.4, T1.5 |
| **Phase 2** ||||
| T2.1 | Parsers and `ParseError` | FR-6.1, FR-6.9, AD-6, AD-7 | T0.3 |
| T2.2 | Importer service and summary; importing twice | FR-6.2–FR-6.4, FR-6.8 | T2.1, T1.3 |
| T2.3 | Import route and `limits.py`: size, format, errors | FR-6.5, FR-6.6 | T2.2 |
| T2.4 | Sample files (emails at `example.com`) and invalid files | Deliverable 4 | T1.1, T2.1 |
| T2.5 | `test_import_*`; Postman | Acceptance | T2.3, T2.4 |
| **Phase 3** ||||
| T3.1 | `keywords.py`, `classifier.py` | FR-7.1–FR-7.5 | T1.1 |
| T3.2 | Endpoint, storing the result inside `store.update`, decision log (checked in a separate process) | FR-7.1, FR-7.7, FR-7.10 | T3.1, T0.4 |
| T3.3 | Flag on create and import | FR-1.6, FR-6.7, FR-7.6 | T3.2, T2.2 |
| T3.4 | Manual override | FR-7.8, FR-7.9 | T3.2 |
| T3.5 | `test_categorization`; Postman | Acceptance | T3.2–T3.4 |
| **Phase 4** ||||
| T4.1 | Vite project, API client, proxy | AD-2, AD-5, FR-8.8 | Phase 3 |
| T4.2 | List, filters, details, delete | FR-8.1, FR-8.3, FR-8.9 | T4.1 |
| T4.3 | Forms and validation | FR-8.2 | T4.1 |
| T4.4 | Import and classification views | FR-8.4, FR-8.5 | T4.1 |
| T4.5 | Feedback, states, responsive layout, keyboard | FR-8.6, FR-8.7, FR-8.10 | T4.2–T4.4 |
| T4.6 | Serve the build from FastAPI; 404, 405 and `Allow` tested with a temporary `dist` | D10, FR-9.2 | T4.1 |
| T4.7 | Vitest tests with the coverage gate; `docs/ui-checklist.md` filled in | FR-8, acceptance | T4.2–T4.6 |
| **Phase 5** ||||
| T5.1 | `test_integration` | Task 6, FR-3.7 | Phase 4 |
| T5.2 | `test_performance` | Task 3 | Phase 4 |
| T5.3 | Coverage gaps and report (`docs/coverage-report.md`) | Coverage, deliverable 2 | T5.1, T5.2 |
| T5.4 | `demo/run.sh`, seed, sample requests | FR-10.2 | Phase 4 |
| **Phase 6** ||||
| T6.1 | README (with Frontend setup and run, and Context-Model-Prompt examples), HOWTORUN | Tasks 4 and 5 | Phase 5 |
| T6.2 | API_REFERENCE | Task 4 | Phase 5 |
| T6.3 | ARCHITECTURE | Task 4 | Phase 5 |
| T6.4 | TESTING_GUIDE | Task 4 | Phase 5 |
| T6.5 | Check every command and example | Acceptance | T6.1–T6.4 |
| **Phase 7** ||||
| T7.0 | Throughout, from Phase 0: add durable entries (at least 5) and recall them in a later session | Task 7, requirements 2 and 3 | T0.1 |
| T7.1 | `docs/memory-setup.md`, `docs/memory-export.md`, README section Memory plugin | Task 7, requirements 4 and 5 | T7.0, Phase 6 |
| T7.2 | Audit against every TASKS.md requirement and deliverable | Acceptance | T7.1 |

Document authorship (T6.x). Copilot and Grok are products, so the model shown in their picker is recorded when used:

| Document | Model |
|---|---|
| README, HOWTORUN | Claude Sonnet 5.5 |
| API_REFERENCE | GitHub Copilot, model recorded when used, not a Claude model |
| ARCHITECTURE | Claude Opus 5.5; one critique from Grok, model recorded when used |
| TESTING_GUIDE | Claude Haiku 5.5 |

Claude Code checks all of them against the code.

### 12.1 Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-1.1–1.4, 1.7, 1.8 | T1.1, T1.3, T1.4 | `test_ticket_api`, `test_ticket_model` |
| FR-1.5 | T1.3 | `test_ticket_api` |
| FR-1.6 | T3.3 | `test_categorization` |
| FR-2.1–2.4 | T1.4, T1.5 | `test_ticket_api` |
| FR-3.1–3.6 | T1.3, T1.4 | `test_ticket_api` |
| FR-3.7 | T1.2, T5.1 | `test_integration` |
| FR-4.1, 4.2 | T1.4 | `test_ticket_api` |
| FR-5.1–5.6, 5.8–5.10 | T1.1 | `test_ticket_model` |
| FR-5.7 | T1.4 | `test_ticket_api` |
| FR-6.1–6.5, 6.9–6.12 | T2.1–T2.3 | `test_import_*` |
| FR-6.6 | T2.3 | `test_ticket_api` |
| FR-6.7 | T3.3 | `test_integration` |
| FR-6.8 | T2.2, T2.5 | `test_import_csv` |
| FR-7.1–7.10 | T3.1–T3.4 | `test_categorization` |
| FR-8.1–8.6, 8.8–8.11 | T4.1–T4.5 | Vitest |
| FR-8.7 | T4.5 | `docs/ui-checklist.md` |
| FR-9.1 | T1.4, T2.3 | `test_ticket_api` |
| FR-9.2, 9.3 | T0.3, T4.6 | `test_app`, `test_ui` |
| FR-9.4 | T1.4 | `test_ticket_api` |
| FR-10.1 | T0.2 | `test_app` |
| FR-10.2 | T5.4 | `test_demo`; manual run of UF-6 |

## 13. Known limitations to document
Data lost on restart; one process only; last write wins; no authentication, rate limiting or pagination; no duplicate detection; historical dates are not imported; a file or body with server-owned fields such as `id` or `created_at` is rejected (a CSV with such columns as a whole, JSON and XML per record); reserved email domains are invalid; English keywords only; negation not understood ("non-critical" counts as "critical"); no link to a single ticket in the UI (no router).
