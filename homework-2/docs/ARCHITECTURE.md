# Architecture

For technical leads. How the customer support system is built, why, and what it costs. The contracts are in [API_REFERENCE.md](API_REFERENCE.md), the decisions with their rejected alternatives in the [product plan](product-execution-plan.md) (D-x) and the [technical plan](technical-implementation-plan.md) (AD-x).

## 1. Overview

One Python process serves a JSON API and the built React UI from one address and keeps all tickets in memory.

```mermaid
flowchart TB
    Browser["Browser: React UI<br/>api/client.js is the only caller of fetch"]
    Client["API client<br/>curl, Postman, scripts"]

    subgraph Process["One uvicorn process"]
        Limit["limits.py<br/>body limit middleware"]
        subgraph Routes["routes/ - HTTP only"]
            Health["health.py"]
            Tickets["tickets.py"]
            Imports["imports.py"]
            UI["ui.py<br/>index.html and assets"]
        end
        Models["models.py<br/>validation rules"]
        subgraph Services["services/ - business rules"]
            TicketService["tickets.py"]
            Importer["importer.py"]
            Classifier["classifier.py, keywords.py"]
            Decisions["decisions.py"]
        end
        Parsers["parsers/<br/>CSV, JSON, XML"]
        Store["store.py<br/>dict and one lock"]
        Errors["errors.py<br/>one error format"]
    end
    Log["stderr log"]

    Browser --> Limit
    Client --> Limit
    Limit --> Routes
    Tickets --> TicketService
    Imports --> Importer
    Importer --> Parsers
    Importer --> TicketService
    TicketService --> Classifier
    TicketService --> Decisions
    TicketService --> Store
    Decisions --> Log
    Routes -. "bodies and queries" .-> Models
    Importer -. "each record" .-> Models
    Routes -. "exceptions" .-> Errors
```

Dependencies point one way: routes → services → parsers and store. Services, parsers, models and the store never import FastAPI, so they can be tested without HTTP.

## 2. Components

| Component | Responsibility | Must not |
|---|---|---|
| `app.py` | Builds an application with its own store; tests create as many as they need | Listen on a port |
| `config.py` | Reads environment variables (`LOG_LEVEL`); the only module that does | Be bypassed: no other module reads the environment |
| `limits.py` | Stops a body over 5 MB plus 64 KiB of multipart framing, with or without `Content-Length` | Know about tickets |
| `routes/` | HTTP in and out, status codes, strict query parameters | Contain business rules |
| `models.py` | Validation rules, immutable types | Read the store |
| `services/tickets.py` | Defaults, dates, resolution time, override rules | Know about requests |
| `services/importer.py` | Chooses a parser, validates each record, builds the summary | Know about requests |
| `services/classifier.py` | Pure function: subject and description → suggestion | Read or store anything |
| `services/keywords.py` | The keyword rules, as data | Contain the algorithm |
| `services/decisions.py` | One log line per classification or override | Log anything the customer wrote |
| `parsers/` | Bytes → raw records, or `ParseError` for the whole file | Validate tickets |
| `store.py` | Holds frozen tickets; six atomic operations under one lock (section 7) | Contain business rules |
| `errors.py`, `details.py` | Every exception → `{"error", "details"}`; `limits.py` sits outside the handlers and writes its 413 in the same format | Echo field values |
| `openapi.py` | Documents the 400 contract instead of FastAPI's 422 | Change how a request is handled |
| `frontend/` | React UI; state in `App` and hooks, no router and no state library | Contain ticket data |

`validation.js` in the UI repeats the rules of `models.py` so that agents see problems before sending. The server stays the authority; the email cases, the most intricate rule, are one shared file (`tests/fixtures/email_cases.json`), tested by both sides. The other rules (required fields, lengths, number of tags) are written twice, and only separate tests on each side protect them from drifting apart. The client may be looser than the server, never stricter.

## 3. Data flows

### 3.1 Create a ticket with classification

```mermaid
sequenceDiagram
    actor Client
    participant Limit as limits.py
    participant Route as routes/tickets.py
    participant Service as TicketService
    participant Classifier
    participant Store as TicketStore
    participant Log as Decision log
    participant Errors as errors.py

    Client->>Limit: POST /tickets?auto_classify=true
    alt declared or received body over the limit
        Limit-->>Client: 413
    end
    Limit->>Route: body
    Note over Route: validate query and body (models.py)
    alt any problem
        Route-->>Errors: exception
        Errors-->>Client: 400 with every problem
    end
    Route->>Service: create(data, auto_classify)
    Service->>Classifier: classify(subject, description)
    Classifier-->>Service: suggestion
    Note over Service: fill only the values<br/>the client did not send
    Service->>Store: add(ticket)
    Service->>Log: one line
    Service-->>Route: ticket
    Route-->>Client: 201, Location, ticket
```

### 3.2 Import a file

```mermaid
sequenceDiagram
    actor Client
    participant Route as routes/imports.py
    participant Importer as ImportService
    participant Parser
    participant Service as TicketService
    participant Store as TicketStore
    participant Errors as errors.py

    Client->>Route: POST /tickets/import (multipart)
    Note over Route: one named file, strict query
    alt file over 5 MB
        Route-->>Errors: exception
        Errors-->>Client: 413
    end
    Route->>Importer: run(filename, bytes, auto_classify)
    alt unknown extension
        Importer-->>Errors: exception
        Errors-->>Client: 415
    end
    Importer->>Parser: parse(bytes)
    alt malformed, empty or over a limit
        Parser-->>Errors: exception
        Errors-->>Client: 400, nothing stored
    end
    Parser-->>Importer: raw records
    loop every record
        Note over Importer: validate with TicketCreate
        alt more than 100,000 problems so far
            Importer-->>Errors: exception
            Errors-->>Client: 400, nothing stored
        end
    end
    Importer->>Service: create_many(valid records)
    Service->>Store: add_many, all at once
    Importer-->>Route: summary
    Route-->>Client: 200, total, successful, failed, errors
```

An exception passes unchanged through the layers above it; the dashed arrows to `errors.py` leave those layers out. The limits apply in this order:

| Order | Where | Limit | Failure |
|---|---|---|---|
| 1 | `limits.py`, while the body arrives | 5 MB plus 64 KiB of multipart framing, for the whole body | 413 |
| 2 | `routes/imports.py`, after multipart parsing | Exactly 5 MB for the file itself | 413 |
| 3 | `parsers/` | 10,000 records; 100 levels in XML | 400 for the file |
| 4 | `models.py`, for each record; for XML already in the parser | 50 tags, 100 fields | The record fails |
| 5 | `services/importer.py`; for XML also in the parser | 100,000 problems in the whole file | 400 for the file |

Limits 1 and 2 differ because the middleware cannot tell the file from its framing. Limit 5 is needed although 1 to 4 have passed: a small file can still produce a very long report (D36).

### 3.3 Override and classify again

```mermaid
sequenceDiagram
    actor Agent
    participant Service as TicketService
    participant Store as TicketStore

    Agent->>Service: PUT with another category
    Service->>Store: update(id, change)
    Note over Store: under the lock: category or priority differs from the stored one:<br/>keep the suggestion, mark it manual
    Store-->>Agent: ticket, source manual
    Agent->>Service: POST auto-classify
    Service->>Store: update(id, change)
    Note over Store: under the lock: classify the stored text,<br/>apply the result
    Store-->>Agent: suggestion, and the source of the ticket is auto again
```

The comparison only detects an override; it never rejects a write, so the last write wins (D29). A PUT with the same category and priority keeps the suggestion and its source.

On this endpoint alone the classifier runs inside the lock, on purpose: the suggestion always belongs to the text it is stored with. Creation and import classify before they take the lock. The alternative is to classify outside the lock, compare the text under it and retry if it changed. It would gain little: the classifier is pure Python, so the interpreter runs one classification at a time anyway. It becomes right when classification is slow (section 7). The decision is logged after the lock is released.

## 4. Design decisions and trade-offs

| Decision | Why | What it costs |
|---|---|---|
| In-memory store with one lock (AD-3, D1) | Persistence is not required; tickets are frozen, so readers never see a half-changed one | Data is lost on restart; one process only; every write waits for the others |
| Synchronous endpoints (AD-4) | Work runs in a thread pool and does not block the event loop | Threads share the CPU, so a large import slows other requests; body reading and validation still run in the loop |
| One validation model for API and import (AD-7) | The same rules and messages everywhere | Parsers return raw records, and the importer merges structural and rule problems |
| Keyword rules instead of an AI model (AD-8) | Predictable, testable, explainable; no network or cost | English only; "non-critical" counts as "critical" |
| 400 with one error format instead of 422 (AD-10, D2) | Clients handle one shape; all problems arrive at once | FastAPI's handlers and OpenAPI document are adapted |
| Partial import (D3) | One bad record does not block the rest | Clients must read `failed`, not only the status 200 |
| Suggestion kept apart from the values in force (D26) | An override does not destroy the explanation | Two places hold a category; the ticket's own one counts |
| PUT requires category, priority and status (D15) | A forgotten status cannot reopen a resolved ticket | Clients send the full ticket |
| Last write wins (D29) | Conflict detection is not required | A simultaneous edit can be lost, though versions never mix |
| UI and API on one address (D10, AD-5) | One command to start, no CORS | The UI must be built before the server starts |
| No router or state library in the UI | Five views, one level of state | No link to a single ticket |

## 5. Security

| Risk | Control |
|---|---|
| XML entity expansion and external entities | defusedxml with DTDs forbidden; namespaces rejected |
| Oversized or endless body | Middleware counts bytes, whatever `Content-Length` says; exact file check in the endpoint |
| A small file that produces a huge report | Limits: 10,000 records (D32), 50 tags and 100 fields (D35), 100,000 problems (D36) |
| Deep nesting, oversized numbers | 100 levels in XML; parser failures become 400 |
| Unknown or server-owned fields | Rejected by name |
| Script injection | React escapes all text; no raw HTML is inserted |
| Personal data in logs | Decisions hold ids, values and keywords of the rules, never what the customer wrote |
| Internals in errors | Generic 500; the stack trace is only in the server log |

Not covered: authentication, authorisation, rate limiting, TLS. The demo listens on 127.0.0.1 only. Do not expose the service without them.

## 6. Performance

Medians on an Apple M2 Max (12 cores, 32 GB), without coverage; thresholds are about 5 times the median with coverage on, and catch large regressions only. Both are explained in the [testing guide](TESTING_GUIDE.md).

| Operation | Median | What limits it |
|---|---|---|
| Create one ticket | 0.7 ms | HTTP and validation |
| Classify 2000 characters | 1.5 ms | One pattern per keyword, linear in the text |
| Import 1000 CSV records, classified | 104 ms | Validation and classification of each record |
| Import 10,000 records, almost 5 MB, classified | 3.4 s | As above; the limits make this the largest import |
| List 1000 tickets, two filters, 100 matches | 1.3 ms | A scan of all tickets, then JSON of the matches |
| 100 reads by 20 threads | 95 ms | HTTP |

- Filters scan every ticket and the list is sorted on each request: fine for thousands, not for millions.
- There is no pagination (D13): the answer grows with the store. The whole list of 10,000 tickets took about 23 ms and 4.9 MB of JSON, 1000 tickets 3 ms and 0.5 MB (a single run on 2026-12-01 with the in-process test client; not part of the benchmarks). Nothing limits it on the server. The UI puts 100 rows on the page at a time (D40).
- The lock is not held while JSON is built, or during an import's parsing, validation and classification; `add_many` holds it only to add the finished tickets. A single classification does hold it, for about the 1.5 ms above.

## 7. If the requirements grow

| Need | First step |
|---|---|
| Keep data, or several processes | Replace `store.py` by a database; its six operations are the whole interface: `add(ticket)`, `add_many(tickets)`, `get(id)`, `list()`, `update(id, change)`, `delete(id)`. `update` already takes a function from the current ticket to the new one, so it becomes a transaction |
| Many tickets | Pagination and indexes on the filter fields |
| Detect conflicting edits | Return an `ETag` from `updated_at`, which strictly increases, and check `If-Match` |
| Users and roles | Authentication before the routes; `assigned_to` becomes a reference |
| Better suggestions | Another implementation of `classify(subject, description)`; the rest does not change, unless it is slow: then it must leave the lock |
