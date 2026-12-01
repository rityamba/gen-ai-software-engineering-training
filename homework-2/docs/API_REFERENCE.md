# Customer Support Ticket API

## Base URL

Start the API with `demo/run.sh` from the `homework-2` directory:

```bash
demo/run.sh
```

Base URL: `http://127.0.0.1:8000`

- JSON bodies need the header `Content-Type: application/json`; without it the answer is 400.
- Ticket import uses `multipart/form-data` with one file part named `file`.
- The API has no authentication.
- Interactive documentation is at `/docs`, the OpenAPI document at `/openapi.json`.
- Times are ISO 8601 in UTC, with microseconds. The ids and times in the examples differ from yours.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Check that the API is running |
| `POST` | `/tickets` | Create one ticket |
| `GET` | `/tickets` | List tickets; optional exact-match filters |
| `GET` | `/tickets/{id}` | Get one ticket |
| `PUT` | `/tickets/{id}` | Replace all editable ticket fields |
| `DELETE` | `/tickets/{id}` | Delete one ticket |
| `POST` | `/tickets/import` | Import CSV, JSON or XML records |
| `POST` | `/tickets/{id}/auto-classify` | Classify and apply a category and priority |

### GET /health

Purpose: report service health.

Parameters: none.

Request:

```bash
curl -i http://127.0.0.1:8000/health
```

Response, `200 OK`:

```json
{"status":"ok"}
```

Status codes: `200`.

### POST /tickets

Purpose: create a ticket.

Parameters:

| Name | Location | Required | Default |
|---|---|---:|---|
| `auto_classify` | query | no | `false` |

With `auto_classify=true` the result is stored in `classification`, and fills `category` and `priority` if the body leaves them out. Unknown or repeated query parameters are invalid. The [data models](#data-models) list the fields of the body.

Request:

```bash
TICKET_ID=$(curl -sS -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST-1000",
    "customer_email": "anna.novak@example.com",
    "customer_name": "Anna Novak",
    "subject": "Cannot log in to my account",
    "description": "I cannot access my account since this morning."
  }' | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
```

Response, `201 Created`; the `Location` header is `/tickets/{id}`:

```json
{
  "customer_id": "CUST-1000",
  "customer_email": "anna.novak@example.com",
  "customer_name": "Anna Novak",
  "subject": "Cannot log in to my account",
  "description": "I cannot access my account since this morning.",
  "assigned_to": null,
  "tags": [],
  "metadata": {
    "source": "api",
    "browser": null,
    "device_type": null
  },
  "category": "other",
  "priority": "medium",
  "status": "new",
  "id": "6f1e1c1a-9a53-4c5e-8a0e-0f6d0d8f2b11",
  "created_at": "2026-11-30T19:15:41.740999Z",
  "updated_at": "2026-11-30T19:15:41.740999Z",
  "resolved_at": null,
  "classification": null
}
```

Status codes: `201`, `400`, `413`.

### GET /tickets

Purpose: list tickets. Results are newest created first. Filters combine with AND.

Parameters:

| Name | Required |
|---|---:|
| `category` | no |
| `priority` | no |
| `status` | no |
| `assigned_to` | no |
| `customer_id` | no |

Unknown, repeated or empty parameters are invalid.

Request:

```bash
curl -G http://127.0.0.1:8000/tickets \
  --data-urlencode "category=other" \
  --data-urlencode "customer_id=CUST-1000"
```

Response, `200 OK`; `[]` if nothing matches:

```json
[
  {
    "customer_id": "CUST-1000",
    "customer_email": "anna.novak@example.com",
    "customer_name": "Anna Novak",
    "subject": "Cannot log in to my account",
    "description": "I cannot access my account since this morning.",
    "assigned_to": null,
    "tags": [],
    "metadata": {
      "source": "api",
      "browser": null,
      "device_type": null
    },
    "category": "other",
    "priority": "medium",
    "status": "new",
    "id": "6f1e1c1a-9a53-4c5e-8a0e-0f6d0d8f2b11",
    "created_at": "2026-11-30T19:15:41.740999Z",
    "updated_at": "2026-11-30T19:15:41.740999Z",
    "resolved_at": null,
    "classification": null
  }
]
```

Status codes: `200`, `400`.

### GET /tickets/{id}

Purpose: get one ticket.

Parameters: `id`, a UUID with hyphens, in any case. Anything else is 404.

Request:

```bash
curl -i "http://127.0.0.1:8000/tickets/$TICKET_ID"
```

Response, `200 OK`:

```json
{
  "customer_id": "CUST-1000",
  "customer_email": "anna.novak@example.com",
  "customer_name": "Anna Novak",
  "subject": "Cannot log in to my account",
  "description": "I cannot access my account since this morning.",
  "assigned_to": null,
  "tags": [],
  "metadata": {
    "source": "api",
    "browser": null,
    "device_type": null
  },
  "category": "other",
  "priority": "medium",
  "status": "new",
  "id": "6f1e1c1a-9a53-4c5e-8a0e-0f6d0d8f2b11",
  "created_at": "2026-11-30T19:15:41.740999Z",
  "updated_at": "2026-11-30T19:15:41.740999Z",
  "resolved_at": null,
  "classification": null
}
```

Status codes: `200`, `404`.

### PUT /tickets/{id}

Purpose: replace all editable fields and update resolution state.

Parameters: `id`, a UUID with hyphens, in any case. Anything else is 404.

The body requires `customer_id`, `customer_email`, `customer_name`, `subject`, `description`, `category`, `priority`, and `status`. Omitted `assigned_to`, `tags`, and `metadata` reset to defaults.

Request:

```bash
curl -i -X PUT "http://127.0.0.1:8000/tickets/$TICKET_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST-1000",
    "customer_email": "anna.novak@example.com",
    "customer_name": "Anna Novak",
    "subject": "Cannot log in to my account",
    "description": "I cannot access my account since this morning.",
    "assigned_to": "agent-1",
    "tags": ["vip"],
    "metadata": {
      "source": "email",
      "browser": "Firefox 130",
      "device_type": "mobile"
    },
    "category": "account_access",
    "priority": "urgent",
    "status": "in_progress"
  }'
```

Response, `200 OK`:

```json
{
  "customer_id": "CUST-1000",
  "customer_email": "anna.novak@example.com",
  "customer_name": "Anna Novak",
  "subject": "Cannot log in to my account",
  "description": "I cannot access my account since this morning.",
  "assigned_to": "agent-1",
  "tags": ["vip"],
  "metadata": {
    "source": "email",
    "browser": "Firefox 130",
    "device_type": "mobile"
  },
  "category": "account_access",
  "priority": "urgent",
  "status": "in_progress",
  "id": "6f1e1c1a-9a53-4c5e-8a0e-0f6d0d8f2b11",
  "created_at": "2026-11-30T19:15:41.740999Z",
  "updated_at": "2026-11-30T19:15:41.770779Z",
  "resolved_at": null,
  "classification": {
    "category": null,
    "priority": null,
    "confidence": 0.0,
    "reasoning": "Set manually",
    "keywords_found": [],
    "source": "manual",
    "classified_at": null,
    "overridden_at": "2026-11-30T19:15:41.770779Z"
  }
}
```

Changing the category or priority marks the classification as `manual`. An invalid body is reported before an unknown id.

Status codes: `200`, `400`, `404`, `413`.

### POST /tickets/{id}/auto-classify

Purpose: apply the rule-based suggestion to an existing ticket. It replaces the category and priority, also after a manual override. No body is needed. The answer is the suggestion; `GET /tickets/{id}` returns the whole ticket.

Parameters: `id`, a UUID with hyphens, in any case. Anything else is 404.

Request:

```bash
curl -i -X POST "http://127.0.0.1:8000/tickets/$TICKET_ID/auto-classify"
```

Response, `200 OK`:

```json
{
  "category": "account_access",
  "priority": "urgent",
  "confidence": 0.65,
  "reasoning": "Category account_access: matched \"login\", \"account access\". Priority urgent: matched \"can't access\".",
  "keywords_found": ["login", "account access", "can't access"]
}
```

Status codes: `200`, `404`.

### POST /tickets/import

Purpose: import one CSV, JSON or XML file. Valid records are stored; failed records are reported.

Parameters:

| Name | Location | Required | Default |
|---|---|---:|---|
| `file` | multipart form | yes | — |
| `auto_classify` | query | no | `false` |

Send exactly one named file. No extra parts are accepted. The status is 200 even if every record failed: read `failed`. Importing a file twice stores its tickets twice.

Request:

```bash
curl -i -X POST "http://127.0.0.1:8000/tickets/import" \
  -F "file=@tests/fixtures/sample_tickets.csv"
```

Response, `200 OK`:

```json
{
  "total": 50,
  "successful": 50,
  "failed": 0,
  "errors": []
}
```

A file with two invalid records:

```bash
curl -i -X POST "http://127.0.0.1:8000/tickets/import?auto_classify=true" \
  -F "file=@tests/fixtures/invalid/mixed_records.csv"
```

```json
{
  "total": 4,
  "successful": 2,
  "failed": 2,
  "errors": [
    {
      "record": 2,
      "details": [
        {"field": "customer_email", "message": "Must be a valid email address"},
        {"field": "description", "message": "String should have at least 10 characters"}
      ]
    },
    {
      "record": 4,
      "details": [
        {"field": "metadata.source", "message": "Input should be 'web_form', 'email', 'api', 'chat' or 'phone'"},
        {"field": "priority", "message": "Input should be 'urgent', 'high', 'medium' or 'low'"}
      ]
    }
  ]
}
```

A problem with a record as a whole (for example, it is not an object, or it has more cells than the header) has the field `record`. A structural problem of one XML field has the name of that field, such as `subject` or `tags.0`.

Status codes: `200`, `400`, `413`, `415`.

### DELETE /tickets/{id}

Purpose: delete one ticket.

Parameters: `id`, a UUID with hyphens, in any case. Anything else is 404.

Request:

```bash
curl -i -X DELETE "http://127.0.0.1:8000/tickets/$TICKET_ID"
```

Response: `204 No Content` with no body.

Status codes: `204`, `404`.

## Data models

### Ticket input

Create and update use the same editable fields. `TicketCreate` supplies defaults for create; `TicketUpdate` requires `category`, `priority`, and `status`.

| Field | Create | Update | Type | Limits or default |
|---|---|---|---|---|
| `customer_id` | required | required | string | after trimming, at least 1 character |
| `customer_email` | required | required | string | valid email, stored as sent; no display name, no reserved domain such as `.test` |
| `customer_name` | required | required | string | after trimming, at least 1 character |
| `subject` | required | required | string | 1–200 characters after trimming |
| `description` | required | required | string | 10–2000 characters after trimming |
| `category` | optional | required | enum | create default `other`; with `auto_classify`, the suggestion |
| `priority` | optional | required | enum | create default `medium`; with `auto_classify`, the suggestion |
| `status` | optional | required | enum | create default `new` |
| `assigned_to` | optional | optional | string or `null` | if supplied, at least 1 character after trimming |
| `tags` | optional | optional | array of strings | at most 50; each tag at least 1 character after trimming; create/update default `[]` |
| `metadata` | optional | optional | object | create/update default with `source: api` and other fields `null` |

Metadata fields:

| Field | Required | Type | Default |
|---|---:|---|---|
| `source` | no | enum | `api` |
| `browser` | no | string or `null`, not blank | `null` |
| `device_type` | no | enum or `null` | `null` |

`null` is accepted only for `assigned_to`, `browser` and `device_type`. Unknown fields and server-owned fields (`id`, `created_at`, `updated_at`, `resolved_at`, `classification`) are rejected, so the answer of a `GET` cannot be sent back unchanged. A request or record has at most 100 fields. Text must be valid Unicode.

### Ticket

The ticket fields include all editable fields plus server-owned fields.

| Field | Type |
|---|---|
| `customer_id` | string |
| `customer_email` | string |
| `customer_name` | string |
| `subject` | string |
| `description` | string |
| `assigned_to` | string or `null` |
| `tags` | array of strings |
| `metadata` | object |
| `category` | category enum |
| `priority` | priority enum |
| `status` | status enum |
| `id` | UUID |
| `created_at` | ISO 8601 UTC timestamp |
| `updated_at` | ISO 8601 UTC timestamp |
| `resolved_at` | ISO 8601 UTC timestamp or `null` |
| `classification` | classification object or `null` |

- `updated_at` strictly increases with every update and classification.
- `resolved_at` is set when `status` becomes `resolved` or `closed`, kept between these two, and `null` again in any other status. Any status can change to any other.
- `classification` is the last suggestion, or `null` if there was none; the ticket's own `category` and `priority` are the values in force.

Metadata object field order: `source`, `browser`, `device_type`.

### Classification

| Field | Type |
|---|---|
| `category` | category enum or `null` |
| `priority` | priority enum or `null` |
| `confidence` | number from `0` to `1` |
| `reasoning` | string |
| `keywords_found` | array of strings |
| `source` | `auto` or `manual` |
| `classified_at` | ISO 8601 UTC timestamp or `null` |
| `overridden_at` | ISO 8601 UTC timestamp or `null` |

### Suggestion

An auto-classify result has this shape:

| Field | Type |
|---|---|
| `category` | category enum |
| `priority` | priority enum |
| `confidence` | number from `0` to `1` |
| `reasoning` | string |
| `keywords_found` | array of strings |

### Import summary

| Field | Type |
|---|---|
| `total` | integer |
| `successful` | integer |
| `failed` | integer |
| `errors` | array of record errors |

Record error:

| Field | Type |
|---|---|
| `record` | integer, starting at 1 |
| `details` | array of `{ "field": string, "message": string }` |

### Enum values

| Enum | Values |
|---|---|
| Category | `account_access`, `technical_issue`, `billing_question`, `feature_request`, `bug_report`, `other` |
| Priority | `urgent`, `high`, `medium`, `low` |
| Status | `new`, `in_progress`, `waiting_customer`, `resolved`, `closed` |
| Source | `web_form`, `email`, `api`, `chat`, `phone` |
| Device type | `desktop`, `mobile`, `tablet` |
| Classification source | `auto`, `manual` |

## Import file formats

Files must be UTF-8, with or without a BOM. The file name extension is matched without regard to case and must end in `.csv`, `.json`, or `.xml`.

| Format | Shape |
|---|---|
| CSV | Header row plus one ticket row per record |
| JSON | Array of ticket objects |
| XML | `<tickets><ticket>…</ticket></tickets>` |

CSV:

- Columns use ticket field names.
- Required columns are `customer_id`, `customer_email`, `customer_name`, `subject`, and `description`.
- `tags` are separated by `;`; empty pieces are skipped.
- Metadata fields are `source`, `browser`, and `device_type`.
- Blank cells count as omitted.
- Spaces around header names are ignored.

```csv
customer_id,customer_email,customer_name,subject,description,category,priority,status,assigned_to,tags,source,browser,device_type
CUST-1,alex@example.com,Alex Example,Cannot log in,I cannot access my account since this morning.,account_access,urgent,new,agent-1,vip,email,Firefox 130,mobile
```

JSON:

```json
[
  {
    "customer_id": "CUST-1",
    "customer_email": "alex@example.com",
    "customer_name": "Alex Example",
    "subject": "Cannot log in",
    "description": "I cannot access my account since this morning.",
    "category": "account_access",
    "priority": "urgent",
    "metadata": {
      "source": "api"
    }
  }
]
```

XML:

```xml
<tickets>
  <ticket>
    <customer_id>CUST-1</customer_id>
    <customer_email>alex@example.com</customer_email>
    <customer_name>Alex Example</customer_name>
    <subject>Cannot log in</subject>
    <description>I cannot access my account since this morning.</description>
    <category>account_access</category>
    <priority>urgent</priority>
    <tags>
      <tag>vip</tag>
    </tags>
    <metadata>
      <source>api</source>
    </metadata>
  </ticket>
</tickets>
```

In XML, tags use `<tags><tag>…</tag></tags>`. Metadata uses nested `<metadata><source>…</source></metadata>` elements.

Limits:

- File: at most 5 × 1024 × 1024 bytes.
- Records: at most 10,000.
- Problems in record validation: at most 100,000.
- Tags: at most 50 per record.
- Fields: at most 100 per record.
- XML nesting: at most 100 levels.

A record fails if it violates the ticket input rules or has structural problems. Valid records in the same file are still stored. CSV rows with more cells than the header fail as records; missing cells count as omitted. JSON elements that are not objects fail as records. XML tickets with repeated fields, attributes, stray text or unexpected nested elements fail as records. Blank XML elements count as omitted.

A file fails, stores no records, and returns `400` if it is malformed, empty, not valid UTF-8, has more than 10,000 records, has more than 100,000 record problems, or violates the file structure. JSON fails if the top level is not an array or it has `NaN` or `Infinity`; XML fails with a DTD, a namespace, a declared encoding other than UTF-8, another root element than `<tickets>`, or more than 100 levels. CSV also fails when required columns are missing or any column is unknown or duplicated. A file that is too large returns `413`, unsupported extensions return `415`; the size is checked first.

## Errors

Every error has the same shape. `details` appears only on validation errors and lists every problem at once; messages never repeat the value that was sent.

### 400 Bad Request

Several problems in `POST /tickets`:

```bash
curl -i -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"customer_email": "bad", "subject": "", "description": "short", "id": "x"}'
```

```json
{
  "error": "Validation failed",
  "details": [
    {"field": "customer_id", "message": "Field required"},
    {"field": "customer_email", "message": "Must be a valid email address"},
    {"field": "customer_name", "message": "Field required"},
    {"field": "subject", "message": "String should have at least 1 character"},
    {"field": "description", "message": "String should have at least 10 characters"},
    {"field": "id", "message": "Extra inputs are not permitted"}
  ]
}
```

| Problem | `field` | Example of `message` |
|---|---|---|
| A field of the body | its path, for example `metadata.source` or `tags.0` | `Field required` |
| A query parameter | its name | `Extra inputs are not permitted`, `Must not be repeated` |
| Body that is not JSON | `body` | `Malformed JSON` |
| Import file | `file` | `Missing column: customer_email` |

### 404 Not Found

Unknown ticket, or an id that is not a UUID:

```json
{"error":"Ticket not found"}
```

Unknown route, which includes a path with a slash at the end such as `/tickets/`:

```json
{"error":"Not Found"}
```

### 405 Method Not Allowed

`PATCH /tickets/1`:

```json
{"error":"Method Not Allowed"}
```

The `Allow` header lists every method of the path, here `DELETE, GET, PUT`.

### 413 Payload Too Large

An import file over 5 MB (5 × 1024 × 1024 bytes), or a body of any request over 5 MB plus 64 KiB.

```json
{"error":"Too large: the limit is 5 MB"}
```

### 415 Unsupported Media Type

```json
{"error":"Unsupported format: use a .csv, .json or .xml file"}
```

### 500 Internal Server Error

```json
{"error":"Internal server error"}
```

## Classification

The classifier examines `subject` and `description` separately. Text is lower-cased, curly apostrophes are normalized, and whitespace is collapsed. Keyword matching requires whole words; a hyphen ends a word, so "security-related" counts as `security`. Each keyword also has variants, such as `log in` and `sign in` for `login`, or `cannot access` for `can't access`; `src/ticket_system/services/keywords.py` lists all of them, and answers name the keyword, not the variant.

Category rules:

| Category | Keywords |
|---|---|
| `account_access` | `login`, `password`, `2fa`, `locked out`, `account access` |
| `billing_question` | `payment`, `invoice`, `refund`, `charge`, `billing`, `subscription` |
| `technical_issue` | `error`, `crash`, `bug`, `defect`, `not working`, `broken`, `timeout`, `freeze` |
| `feature_request` | `feature request`, `enhancement`, `suggestion`, `please add`, `would be nice` |
| `bug_report` | A defect keyword plus a reproduction sign such as `steps to reproduce`, `expected result`, `actual result`, or `reproducible` |
| `other` | No category evidence |

Priority rules, from highest to lowest:

| Priority | Keywords |
|---|---|
| `urgent` | `can't access`, `critical`, `production down`, `security` |
| `high` | `important`, `blocking`, `asap` |
| `low` | `minor`, `cosmetic`, `suggestion` |
| `medium` | None of the above |

A keyword counts once even if it appears several times or in several variants. The category with the most matched keywords wins; a tie goes to the first of `account_access`, `billing_question`, `bug_report`, `technical_issue`, `feature_request`. `bug_report` replaces `technical_issue` only when both a defect and a reproduction sign exist, and then counts both. If several priorities match, the highest priority wins.

Confidence is:

```text
0 if no category evidence
else round(min(0.95, 0.5 + 0.15 * (n - 1)) * n / t, 2)
```

Here `n` is the number of keys for the winning category and `t` is the number of keys for all competing categories.

When classification runs on create or import, a suggestion fills only category or priority values that the client omitted. Explicit values are kept. Classification can be run again later with `POST /tickets/{id}/auto-classify`.

Changing `category` or `priority` with `PUT` marks the stored classification as `manual`, sets `overridden_at` and keeps the previous suggestion. A ticket that was never classified gets `"reasoning": "Set manually"`, as in the example of `PUT`. Changing neither value does not mark it manual. Editing subject or description does not reclassify automatically.

## Limitations

- Tickets and imports are kept in memory and are lost when the process stops.
- One API process owns all data; multiple processes do not share data.
- The last update wins for concurrent updates.
- There is no pagination, duplicate detection, authentication, or rate limiting.
- Historical dates cannot be imported: the server sets `created_at`, `updated_at` and `resolved_at`.
- Classification uses English keyword rules only.
- Negation is not understood: "non-critical" counts as `critical`.
- The API does not accept server-owned fields such as `id`, `created_at`, `updated_at`, `resolved_at`, or `classification`.
- Reserved or display-name email addresses are not accepted.
