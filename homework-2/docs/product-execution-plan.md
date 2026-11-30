# Product & Execution Plan — Intelligent Customer Support System

| | |
|---|---|
| **Document type** | Product & Execution Plan (WHAT we build and in WHAT order) |
| **Companion document** | [technical-implementation-plan.md](technical-implementation-plan.md) (HOW) |
| **Requirements source** | [TASKS.md](../TASKS.md) — the requirements specification |
| **Status** | Product scope agreed: every behaviour is a requirement or decided (D1–D41, [Section 9](#9-decisions)). D11–D22 confirmed and D23–D31 adopted from the independent plan review on 2026-11-29; D32–D41 confirmed on 2026-11-30. |

---

## 1. How to read this document

### 1.1 Source-of-truth rules
1. **The specification wins.** If this plan and TASKS.md disagree, TASKS.md applies.
2. Behaviour the specification does not define is marked **[Decided]**. New gaps are marked **[Proposal]** and are not final until confirmed.
3. Technology belongs to the technical plan and is not decided here.

### 1.2 Labels
| Label | Meaning |
|---|---|
| **[Req]** | Stated in TASKS.md |
| **[Decided — Dx]** | Not in TASKS.md; confirmed, reasoning in [Section 9](#9-decisions) |
| **[Proposal — Dx]** | Not in TASKS.md; awaiting confirmation. None at the moment. |

---

## 2. Product overview and goals

### 2.1 Overview
Support teams receive requests from many channels. This product collects them as tickets, created one by one or imported in bulk from CSV, JSON or XML. It suggests a category and a priority for each ticket, explains the suggestion, and gives agents a web interface for their daily work.

### 2.2 Goals
| # | Goal | Source |
|---|---|---|
| G1 | Clients can create, read, update, delete and filter tickets | [Req] Task 1 |
| G2 | Tickets can be imported in bulk; one bad record does not lose the good ones | [Req] Task 1 |
| G3 | Tickets are categorised and prioritised automatically, with an explanation agents can check and override | [Req] Task 2 |
| G4 | Agents can do all of this in a browser, on desktop and mobile | [Req] Task 5 |
| G5 | Invalid input is rejected with meaningful, field-level messages | [Req] Task 1 |
| G6 | Behaviour is verified by automated tests with more than 85% coverage | [Req] Tasks 3, 6 |
| G7 | Each audience has documentation written for it | [Req] Task 4 |
| G8 | Project knowledge persists across AI sessions through a memory plugin | [Req] Task 7 |

---

## 3. Scope boundaries

### 3.1 In scope
- Ticket lifecycle: create, list, filter, read, update, delete
- Bulk import from CSV, JSON and XML
- Rule-based classification with confidence, reasoning and manual override
- Web interface for agents
- Automated tests, including concurrency and performance
- Sample data: 50 CSV, 20 JSON, 30 XML tickets, and invalid files
- Documentation and memory plugin notes
- Health check, run script, sample requests, Postman collection [Decided — D23]
- Coverage report

### 3.2 Out of scope
| Item | Reason |
|---|---|
| Persistent storage | Not required (D1). Data is lost on restart. |
| Authentication, roles, agent accounts | Not in the specification. `assigned_to` is free text. |
| Classification by an AI model | The specification defines keyword rules; rules are predictable and testable |
| Conversations, comments, attachments, notifications | Not in the specification |
| Pagination | Small volumes (D13). Documented as a limitation. |
| Duplicate detection | Not in the specification (D16) |
| Export of tickets | Not in the specification |
| Importing historical dates | The server owns the dates (D4, D24) |
| Detecting conflicting edits | The last write wins (D29) |
| Languages other than English in classification | The specification's keywords are English |

---

## 4. Target users

| User | Needs |
|---|---|
| **Support agent** | Find the right tickets quickly, edit them, understand and correct the suggested classification |
| **Support lead** | Import existing tickets and see exactly which records failed and why |
| **API client developer** | Clear rules, predictable responses, field-level errors |
| **QA engineer / reviewer** | One-command start-up, sample data, automated tests |

---

## 5. Functional requirements

### FR-1 Create a ticket
- **FR-1.1** A client can create a ticket with the fields of the specification's ticket model [Req].
- **FR-1.2** The system generates the id (UUID), `created_at` and `updated_at` [Req]. Clients cannot set `id`, `created_at`, `updated_at`, `resolved_at` or `classification` [Decided — D4].
- **FR-1.3** Required fields: `customer_id`, `customer_email`, `customer_name`, `subject`, `description`. All others are optional [Decided — D11].
- **FR-1.4** Defaults [Decided — D5 for category and priority; Decided — D11 for the rest]:

  | Field | Default |
  |---|---|
  | `category` | `other` |
  | `priority` | `medium` |
  | `status` | `new` |
  | `assigned_to` | none |
  | `tags` | empty list |
  | `metadata.source` | `api` |
  | `metadata.browser`, `metadata.device_type` | none |
- **FR-1.5** A client may set the initial status, so that historical tickets can be imported [Decided — D12].
- **FR-1.6** Classification can run on creation when the client asks for it; off by default [Req: "optional flag"; Decided — D5]. An unknown or repeated query parameter, or an invalid flag, gives "invalid request", on creation and on import [Decided — D37].
- **FR-1.7** Success gives a "created" outcome [Req] with the ticket and its location [Decided — D2].
- **FR-1.8** A ticket created or imported as `resolved` or `closed` has `resolved_at` equal to `created_at` [Decided — D24].

### FR-2 Retrieve tickets
- **FR-2.1** A client can list all tickets [Req], newest created first, without pagination [Decided — D13].
- **FR-2.2** The list can be filtered by `category`, `priority`, `status`, `assigned_to` and `customer_id`. Filters combine with AND [Req: filtering; Decided — D9: which fields].
- **FR-2.3** An unknown, repeated or empty filter, or an invalid enum value, gives "invalid request" [Decided — D14].
- **FR-2.4** A client can read one ticket by id. An unknown id, or one that is not a UUID, gives "not found" [Req; Decided — D2 for unknown; Decided — D14 for malformed].

### FR-3 Update a ticket
- **FR-3.1** An update replaces all editable fields [Decided — D4].
- **FR-3.2** The required fields of FR-1.3 **and** `category`, `priority` and `status` must be present. Omitted `assigned_to`, `tags` and `metadata` return to their defaults [Decided — D15].
- **FR-3.3** `updated_at` strictly increases on every successful update [Req], including a classification [Decided — D27].
- **FR-3.4** `resolved_at` is set when the status enters `resolved` or `closed` from another status, kept between those two, and cleared on return to an open status [Decided — D4].
- **FR-3.5** Any status may change to any other [Decided — D12].
- **FR-3.6** An invalid update changes nothing [Decided — D2].
- **FR-3.7** If two clients update the same ticket, the last write wins; the result is always exactly one of the submitted versions [Decided — D29].

### FR-4 Delete a ticket
- **FR-4.1** A client can delete a ticket and gets a "no content" outcome [Req].
- **FR-4.2** Deleting an unknown or already deleted ticket gives "not found" [Req].

### FR-5 Validation
- **FR-5.1** `customer_email` must be a valid email address [Req], stored as sent; a display name (`Jo <jo@example.com>`) and reserved domains such as `.test` are invalid [Decided — D30].
- **FR-5.2** `subject` is 1–200 characters and `description` 10–2000 [Req], counted after trimming surrounding whitespace [Decided — D17].
- **FR-5.3** `category`, `priority`, `status`, `metadata.source` and `metadata.device_type` accept only the specification's values [Req].
- **FR-5.4** `customer_id` and `customer_name` must not be blank [Decided — D17].
- **FR-5.5** Every problem is reported at once, each with the field and a message [Decided — D2].
- **FR-5.6** Unknown fields are rejected [Decided — D2].
- **FR-5.7** Rejected tickets are not stored [Decided — D2].
- **FR-5.8** Optional text (`assigned_to`, each tag, `metadata.browser`) must not be blank if supplied. `null` is accepted only for `assigned_to`, `metadata.browser` and `metadata.device_type` [Decided — D25].
- **FR-5.9** Text that is not valid Unicode is rejected [Decided — D25].
- **FR-5.10** A ticket has at most 50 tags, and a request or record at most 100 fields; more is one problem [Decided — D35].

### FR-6 Bulk import
- **FR-6.1** A client can import one CSV, JSON or XML file [Req].
- **FR-6.2** Every record follows the same rules as FR-1 and FR-5. Valid records are stored even if others fail [Decided — D3].
- **FR-6.3** The result reports total, successful and failed counts with error details [Req]; each failure has the record number (from 1) and its field errors [Decided — D3].
- **FR-6.4** A processed file gives a success outcome even if every record failed; the counts tell the result [Decided — D3].
- **FR-6.5** A malformed file, or one with no records, gives "invalid request" with a message explaining the problem, and stores nothing [Req: malformed; Decided — D3: empty].
- **FR-6.6** An unsupported format and a file over 5 MB (5 × 1024 × 1024 bytes) each get their own outcome; too large is reported first [Decided — D3, D28].
- **FR-6.7** Classification can run on import when asked for [Decided — D5].
- **FR-6.8** Importing the same file twice creates the tickets twice [Decided — D16].
- **FR-6.9** A CSV file whose header lacks a required column, or has an unknown or duplicate one, is malformed as a whole. Messages never repeat file content [Decided — D31].
- **FR-6.10** A file with more than 10,000 records [Decided — D32], or with more than 100,000 problems in its records [Decided — D36], is rejected as a whole, like a malformed one.
- **FR-6.11** XML is read strictly: a repeated field, an attribute or an unexpected nested element makes the record fail; a namespace, or nesting deeper than 100 levels, makes the file malformed [Decided — D33].
- **FR-6.12** In CSV and XML, a value that is empty or only whitespace counts as not supplied, and empty pieces of a tag list are skipped. A blank unknown XML field is still unknown [Decided — D34].

### FR-7 Classification
- **FR-7.1** A client can classify an existing ticket. The result has category, priority, confidence (0–1), reasoning and keywords found [Req], and is applied to the ticket [Decided — D6].
- **FR-7.2** Categories follow the specification's six definitions [Req]. `bug_report` needs both a defect and signs of reproduction steps; other defects are `technical_issue` [Decided — D8]. Nothing found gives `other`.
- **FR-7.3** Priority keywords [Req]:

  | Priority | Keywords |
  |---|---|
  | `urgent` | can't access, critical, production down, security |
  | `high` | important, blocking, asap |
  | `low` | minor, cosmetic, suggestion |
  | `medium` | none of the above |

  If several match, the highest wins. Whole words only, in any case; straight and curly apostrophes are the same [Decided — D8]. A hyphen ends a word, so "security-related" counts as "security" [Decided — D38]. "cannot access" and "can not access" count as "can't access" [Decided — D18].
- **FR-7.4** Subject and description are each examined separately [Decided — D18].
- **FR-7.5** Confidence grows with the evidence for the chosen category and falls when other categories also match. No evidence gives 0 [Decided — D19].
- **FR-7.6** On creation and import, classification fills only the values the client did not supply [Decided — D5].
- **FR-7.7** The ticket keeps its latest classification, including confidence [Req; Decided — D7]. It records what the rules **suggested**; the values in force are the ticket's own category and priority [Decided — D26].
- **FR-7.8** An agent can override category or priority by updating the ticket; the classification is then marked as manual, with the time, and the suggestion is kept. An update that leaves both unchanged does not mark it [Req; Decided — D6; Decided — D20 for unchanged values]. A later explicit classification replaces the override [Decided — D6].
- **FR-7.9** Editing the text does not reclassify the ticket by itself [Decided — D20].
- **FR-7.10** Every decision, automatic or manual, is logged without the customer's email or the description [Req; Decided — D7].

### FR-8 Web interface
- **FR-8.1** Ticket list with filters by category, priority and status [Req].
- **FR-8.2** Create and edit forms with client-side validation that matches FR-5 [Req]. On creation, category and priority can be left unspecified, and classification can be requested. New tickets get the source `web_form`; editing keeps the existing source [Decided — D26].
- **FR-8.3** Ticket details, including classification and metadata [Req].
- **FR-8.4** Import of a file, with optional classification, the summary and each failed record shown [Req].
- **FR-8.5** Classification on demand, showing category, priority, confidence and reasoning [Req].
- **FR-8.6** Clear success and error feedback for every operation, including when the server is unreachable [Req].
- **FR-8.7** Usable at 375 px and 1280 px wide [Req: responsive; Decided — D21 for the widths].
- **FR-8.8** All ticket data comes from the API [Req].
- **FR-8.9** Deleting asks for confirmation [Decided — D21].
- **FR-8.10** Loading and empty states are visible; forms and controls work with a keyboard and have labels [Decided — D21].
- **FR-8.11** Tags are entered one per line [Decided — D39]. Long lists appear in steps of 100 [Decided — D40]. Leaving a form with unsaved changes asks for confirmation [Decided — D41].

### FR-9 Error outcomes
- **FR-9.1** Outcomes use appropriate status codes [Req]; validation problems are "invalid request" [Decided — D2].
- **FR-9.2** Unknown routes and wrong methods get a clear outcome in the same error format, whether or not the UI is built [Decided — D2].
- **FR-9.3** Unexpected failures give a generic message and expose no internals [Decided — D2].
- **FR-9.4** An update of an unknown ticket with an invalid body is "invalid request" [Decided — D28].

### FR-10 Operability
- **FR-10.1** A health check reports that the service is up [Decided — D23].
- **FR-10.2** One script starts the product and loads the sample data [Decided — D23].

---

## 6. Main user flows

### UF-1 Handle a ticket
1. An agent creates a ticket in the UI and asks for classification.
2. The agent sees the suggested category, priority, confidence and reasoning.
3. The agent disagrees, changes the category and saves; the ticket shows the classification as manual.
4. The agent moves the ticket to `in_progress`, then `resolved`; the resolution time appears.
5. The agent reopens it; the resolution time disappears.

### UF-2 Import tickets
1. A support lead uploads a file with 10 records, 2 of them invalid.
2. The summary shows 10 total, 8 successful, 2 failed, with the record numbers and reasons.
3. The 8 tickets are in the list.

### UF-3 Reject a broken file
1. The lead uploads a truncated XML file.
2. A message explains that the file could not be read. No tickets were added.

### UF-4 Find work
1. An agent filters by `billing_question` and `urgent`.
2. Only tickets matching both appear. A filter with no matches shows an empty state.

### UF-5 Correct a form
1. An agent submits a form with a bad email and a short description.
2. Both fields show messages before any request is sent.

### UF-6 Start the product
1. A developer runs one script and opens the printed address.
2. The UI shows the 100 sample tickets.

---

## 7. Phases

Every phase ships with tests for its own acceptance criteria, passes all earlier tests, gets an independent review and ends in one commit.

### Phase 0 — Foundation
- **Objective:** a runnable, empty service.
- **Delivers:** FR-9.2, FR-9.3, FR-10.1, test and lint tooling.
- **Depends on:** nothing.
- **Acceptance criteria:**
  - The health check succeeds.
  - Unknown routes, wrong methods, malformed input and unexpected errors follow FR-9.
  - Tests, lint and format checks pass.

### Phase 1 — Tickets
- **Objective:** clients manage valid tickets; invalid input is rejected.
- **Delivers:** FR-1 (except FR-1.6), FR-2, FR-3, FR-4, FR-5.
- **Depends on:** Phase 0.
- **Acceptance criteria:**
  - Create, read, list, update and delete work as specified, including defaults and the resolution time.
  - Each validation rule has a valid and an invalid test, at its boundaries: subject 0/1/200/201 characters, description 9/10/2000/2001.
  - A request with several problems reports all of them and stores nothing.
  - A ticket created as `resolved` or `closed` has a resolution time.
  - An error names every server-owned field a client sends.
  - Each filter works alone and combined.
  - `test_ticket_api` has at least 11 tests and `test_ticket_model` at least 9.

### Phase 2 — Import
- **Objective:** bulk import with an honest summary.
- **Delivers:** FR-6 (except FR-6.7), sample data and invalid files.
- **Depends on:** Phase 1.
- **Acceptance criteria:**
  - The sample files import completely: 50 CSV, 20 JSON, 30 XML.
  - A mixed file stores the valid records and reports each invalid one by number and field.
  - Malformed, empty, wrongly encoded, oversized and unsupported files are rejected with clear messages and store nothing.
  - A hostile file (XML entities or DTD, extreme nesting, oversized numbers) is rejected as malformed.
  - A file of exactly 5 MB is accepted for processing; one byte more is rejected.
  - `test_import_csv` has at least 6 tests, `test_import_json` 5, `test_import_xml` 5.

### Phase 3 — Classification
- **Objective:** explainable suggestions that agents control.
- **Delivers:** FR-1.6, FR-6.7, FR-7.
- **Depends on:** Phases 1 and 2.
- **Acceptance criteria:**
  - Every category and every keyword in technical plan §7.1 has a test.
  - "I expected a refund, the actual amount is wrong" is a billing question.
  - Conflicts, word boundaries and apostrophes follow FR-7.3.
  - Confidence is within 0–1 and 0 without evidence.
  - Client-supplied values survive classification on creation and import.
  - Manual override and later reclassification follow FR-7.8.
  - A separately started service writes every decision to its log, without email or description.
  - `test_categorization` has at least 10 tests.

### Phase 4 — Web interface
- **Objective:** agents do UF-1 to UF-5 in a browser.
- **Delivers:** FR-8.
- **Depends on:** Phases 1–3.
- **Acceptance criteria:**
  - UF-1 to UF-5 pass a manual checklist (flow × 375 px and 1280 px, with expected results); layout cannot be verified in jsdom.
  - Automated tests cover forms, the API client with a failed request, cancelling a delete, loading and empty states, labels and keyboard use.
  - A form with nothing selected for category lets classification fill it.
  - The UI contains no hardcoded ticket data.

### Phase 5 — Integration and performance
- **Objective:** the parts work together under load.
- **Delivers:** Tasks 3 and 6, FR-10.2.
- **Depends on:** Phases 1–4.
- **Acceptance criteria:**
  - Tests cover the full lifecycle, import with classification, at least 20 simultaneous requests, and combined category and priority filters.
  - Simultaneous requests hold these invariants: N creations give N unique ids; after simultaneous updates the ticket equals exactly one submitted version; `resolved_at` agrees with `status`.
  - Performance tests have stated thresholds.
  - `test_integration` and `test_performance` have at least 5 tests each.
  - Coverage is above 85%, for the backend and for the UI separately.
  - UF-6 works.

### Phase 6 — Documentation
- **Objective:** each audience can work from its own document.
- **Delivers:** README, API_REFERENCE, ARCHITECTURE, TESTING_GUIDE and HOWTORUN. TASKS.md says five documents but lists four; HOWTORUN is the fifth [Decided — D22].
- **Depends on:** Phases 0–5.
- **Acceptance criteria:**
  - Each document has all the sections TASKS.md lists for it; the README also has UI setup and run instructions (Task 5).
  - Different AI models wrote different document types; the model and version are recorded.
  - The README shows Context-Model-Prompt in practice, with an example for each kind of work.
  - At least 3 Mermaid diagrams render.
  - Every command and example was run against the live product.

### Phase 7 — Memory and final audit
- **Objective:** show that project memory was used, and that nothing is missing.
- **Delivers:** Task 7: memory setup notes, a curated export, a README section.
- **Depends on:** Phases 0–6. Memory entries themselves are added throughout.
- **Acceptance criteria:**
  - At least 5 durable homework-related entries were added during the work and are exported.
  - A later session recalled them without the project context being pasted again; there is evidence of it.
  - The export has no secrets, personal data or local paths.
  - A teammate can reproduce the setup from the notes.
  - Every TASKS.md requirement passes the audit.

### 7.1 Milestones
| Milestone | Reached when | Delivers |
|---|---|---|
| **M1 Skeleton** | Phase 0 | Runnable service and tests |
| **M2 Core API** | Phases 1–2 | Tickets and import |
| **M3 Feature complete** | Phases 3–4 | Classification and UI |
| **M4 Release candidate** | Phases 5–7 | Tested, documented product |

---

## 8. Dependencies between features

```
Phase 0 Foundation
   └─► Phase 1 Tickets
          └─► Phase 2 Import
                 └─► Phase 3 Classification
                        └─► Phase 4 Web interface
                               └─► Phase 5 Integration and performance
                                      └─► Phase 6 Documentation
                                             └─► Phase 7 Memory and audit
```

---

## 9. Decisions

### 9.1 Decisions approved with the first plan
| ID | Decision | Rationale |
|---|---|---|
| **D1** | Data is kept in memory and lost on restart | Persistence is not required |
| **D2** | One error format for everything; every validation problem is reported at once as "invalid request"; unknown fields are rejected; an unknown id is "not found" | Predictable for clients; a typo in a field name cannot pass silently |
| **D3** | Import allows partial success; malformed or empty files, unsupported formats and files over 5 MB are rejected as a whole | One bad record should not block the rest; the summary keeps it honest |
| **D4** | An update replaces all editable fields; the server owns the id and dates, including the resolution time | Standard meaning of PUT; dates cannot be falsified |
| **D5** | Category and priority default to `other` / `medium`. Classification on creation and import is opt-in and fills only missing values | The specification calls it an optional flag; a person's choice is worth more than a guess |
| **D6** | Explicit classification applies its result; changing category or priority by update is a manual override; a later explicit classification replaces it | The agent's latest action wins |
| **D7** | The ticket keeps its latest classification; decisions are logged without email or description | Explainable, without spreading personal data |
| **D8** | The highest matching priority wins; whole words; both apostrophes; `bug_report` needs reproduction steps | The specification's `technical_issue` ("bugs, errors, crashes") and `bug_report` overlap, so a rule is needed |
| **D9** | Filters: category, priority, status, assigned_to, customer_id, combined with AND | Covers the UI and Task 6 |
| **D10** | The UI and the API are served from one address | One command to start; no cross-origin setup |

### 9.2 Decisions confirmed on 2026-11-29
| ID | Decision | Rejected alternative |
|---|---|---|
| **D11** | Five required fields; defaults as in FR-1.4 | Also require `metadata.source` |
| **D12** | Any initial status and any status change are allowed | A fixed workflow, for example `closed` cannot return to `new` |
| **D13** | Newest first, no pagination | Add `limit` and `offset` |
| **D14** | Strict filters; a malformed id is "not found" | Ignore unknown filters; malformed id is "invalid request" |
| **D15** | An update must include category, priority and status | Omitted fields silently return to defaults: forgetting `status` would reopen a resolved ticket |
| **D16** | No duplicate detection on import | Reject records equal to an existing ticket |
| **D17** | Trim text before checking length; blank names and ids are invalid | Count raw characters |
| **D18** | Examine subject and description; accept "cannot access" variants | Only the literal keywords |
| **D19** | Confidence from category evidence, 0 without evidence | A fixed value per category |
| **D20** | Editing text does not reclassify; unchanged values are not an override | Reclassify on every edit |
| **D21** | 375 px and 1280 px; delete confirmation; loading, empty and keyboard support | Minimum required by TASKS.md |
| **D22** | HOWTORUN is the fifth document | Count `memory-setup.md` as the fifth |

### 9.3 Decisions adopted from the plan review (2026-11-29)
| ID | Decision | Rationale |
|---|---|---|
| **D23** | Health check, run script, sample requests and Postman collection are in scope | Needed to run and verify the product |
| **D24** | Creation as `resolved` or `closed` sets `resolved_at` to `created_at`; historical dates are not imported | Completes D4 and D12 |
| **D25** | Blank optional text and invalid Unicode are rejected; `null` only for nullable fields | A blank `assigned_to` could never be found by a filter; invalid Unicode cannot be returned |
| **D26** | `classification` holds the suggestion; the ticket's own fields hold what is in force. The UI can leave category and priority unspecified | An override must not destroy the suggestion; a form that always sends `other` would disable classification |
| **D27** | Classification is an update: `updated_at` strictly increases | Clients can detect every change |
| **D28** | Invalid body before unknown id; too large before unsupported format | Predictable outcomes |
| **D29** | Simultaneous edits: the last write wins | Conflict detection is not required |
| **D30** | No display names or reserved email domains | Display names were silently dropped by the validator |
| **D31** | Problems with the CSV header reject the file | Otherwise every record fails, with personal data in the messages |

### 9.4 Decisions confirmed on 2026-11-30
| ID | Decision | Rejected alternative |
|---|---|---|
| **D32** | At most 10,000 records per import | No limit: a 5 MB file can hold 2.5 million failing records, and the report would take hundreds of megabytes; or reporting only the first 1000 failures |
| **D33** | Strict XML structure and nesting | Keep the last of repeated values and ignore attributes: data would be lost silently |
| **D34** | Blank CSV and XML values are not supplied | Fail the record, as the API does for blank optional text |
| **D35** | At most 50 tags, and 100 fields per request or record | No limit: one 5 MB record with 1.7 million invalid tags gave a 130 MB answer and took 920 MB of memory |
| **D36** | At most 100,000 reported problems per import | Only D32 and D35: together they still allowed a 65 MB report and 940 MB of memory |
| **D37** | Strict query parameters on creation and import, as on the list (D14) | Ignore unknown ones: a typo in the flag would import everything unclassified, and importing again creates duplicates (D16) |
| **D38** | A hyphen is a word boundary for keywords | A hyphen joins words: "non-critical" would not be urgent, but "password-reset" and "security-related" would be missed |
| **D39** | The form takes one tag per line; blank lines are skipped | Separate with commas: editing would split a tag that contains one |
| **D40** | The UI puts 100 tickets or failed records on the page at a time, with "Show more" and the total | All at once: 10,000 rows or 100,000 problems could freeze the browser |
| **D41** | Leaving a form with unsaved changes asks for confirmation; closing the browser tab does not | Discard silently |

### 9.5 Left to the technical plan
Stack, structure, API contracts and status codes, file formats, concurrency control, the classification algorithm, logging, test tooling, run script.
