# 🎧 Homework 2: Intelligent Customer Support System

> **Student Name**: Marharyta Ilinova
> **Date Submitted**: 2026-12-01
> **AI Tools Used**: Claude Code, GitHub Copilot CLI, Grok

---

## 📋 Overview

A customer support ticket system. A FastAPI service imports tickets from CSV, JSON and XML files, classifies them by category and priority with keyword rules, and offers a REST API to create, read, update, delete and filter them. A React web UI lets agents do the same day-to-day work. The API serves the built UI, so everything runs on one address.

The requirements are in [TASKS.md](TASKS.md). The detailed plans are in [docs/](docs/): the [product plan](docs/product-execution-plan.md) (what to build, requirements FR-x, decisions Dx) and the [technical plan](docs/technical-implementation-plan.md) (how, architecture decisions AD-x).

**How to install, run, test and try the system: [HOWTORUN.md](HOWTORUN.md).**

## ✨ Features

- **Tickets API:** create, list, get, update and delete tickets (`/tickets`). Every problem in a request is reported in one error shape.
- **Filtering:** list tickets by category, priority, status and other fields; filters combine. Unknown or repeated query parameters are rejected.
- **Bulk import:** upload a CSV, JSON or XML file to `POST /tickets/import`. The answer says how many records succeeded and which failed, with the reason for each.
- **Automatic classification:** keyword rules choose a category and a priority and return a confidence and the keywords found. Classify on creation or import with `auto_classify=true`, or later with `POST /tickets/{id}/auto-classify`. A manual change by an agent is marked "Manual" and keeps the suggestion; classifying again replaces it.
- **Safe parsing:** XML with DTDs or entities is refused (defusedxml); request and file sizes are limited; hostile JSON is rejected.
- **Web UI:** ticket list with filters, create and edit forms with validation, details with the classification result, file import with a per-record report, delete with confirmation, unsaved-changes warning. A table on wide screens, cards on narrow ones.
- **Demo tooling:** `demo/run.sh` builds the UI, starts everything and loads 100 sample tickets. `demo/sample-requests.http` has ready-made requests. A Postman collection is in `postman/`.
- **Tests:** 525 backend tests and 131 UI tests; 100% line coverage in both.

## 🏗️ Architecture

Dependencies point one way: routes, then services, then parsers and the store. Services, parsers and the store never import FastAPI.

```mermaid
flowchart TD
    Browser["Browser: React UI (frontend/)"]
    Client["API clients: curl, Postman, REST Client"]

    subgraph API["FastAPI app (app.py: create_app)"]
        Limits["limits.py: body size limit"]
        Errors["errors.py, openapi.py: one error shape"]
        subgraph Routes["routes/"]
            Health["health.py"]
            TicketsR["tickets.py, query.py"]
            ImportsR["imports.py"]
            UI["ui.py: serves frontend/dist"]
        end
        subgraph Services["services/"]
            TicketSvc["tickets.py"]
            ImportSvc["importer.py"]
            Classifier["classifier.py, keywords.py, decisions.py"]
        end
        subgraph Parsers["parsers/"]
            CSV["csv_parser.py"]
            JSON["json_parser.py"]
            XML["xml_parser.py"]
        end
        Models["models.py: validation rules"]
        Store["store.py: in-memory, one lock"]
    end

    Browser -->|"page, JSON, multipart"| Limits
    Client --> Limits
    Limits --> Routes
    TicketsR --> TicketSvc
    ImportsR --> ImportSvc
    ImportSvc --> Parsers
    ImportSvc --> TicketSvc
    ImportSvc --> Models
    TicketSvc --> Classifier
    TicketSvc --> Models
    TicketSvc --> Store
    Routes -. exceptions .-> Errors
```

More: [Architecture decisions](docs/technical-implementation-plan.md) (technical plan, sections 2 and 11) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 🚀 Installation and setup

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) (it installs Python 3.13 if needed) and Node.js with npm. Details: [HOWTORUN.md](HOWTORUN.md#prerequisites).

```bash
cd homework-2
uv sync                       # Python dependencies, into .venv
npm --prefix frontend ci      # UI dependencies
```

### Quick start

```bash
demo/run.sh
```

This installs what is missing, builds the UI, starts the API and the UI on `http://127.0.0.1:8000`, waits until `GET /health` answers and loads 100 sample tickets. Open `http://127.0.0.1:8000/` and press `Ctrl+C` to stop. Options (`PORT`, `LOG_LEVEL`, `--no-seed`) and manual start: [HOWTORUN.md](HOWTORUN.md).

## 🖥️ Frontend

The UI is a React 19 and Vite project in `frontend/`, with plain CSS.

```bash
npm --prefix frontend ci            # install
npm --prefix frontend run dev       # dev server on http://localhost:5173
npm --prefix frontend run build     # production build into frontend/dist
npm --prefix frontend test          # Vitest with coverage (gate: 86% of lines)
npm --prefix frontend run lint      # ESLint
```

- **Dev server and proxy:** `vite.config.js` proxies `/tickets` and `/health` to `http://localhost:8000`. Start the API on port 8000 first, then open the address Vite prints. Hot reload applies to the UI only.
- **One address in production:** after `npm --prefix frontend run build`, the API serves `frontend/dist` itself: `GET /` returns `index.html` and `GET /assets/...` the built files. No second server and no CORS. If `frontend/dist` is missing, the API still works and `/` is an unknown route.
- **Manual checks:** [docs/ui-checklist.md](docs/ui-checklist.md).

[![Ticket list with 100 sample tickets](docs/screenshots/ui.png)](docs/screenshots/ui.png)

[![Classification result: bug report, urgent, 95%](docs/screenshots/ui-classification.png)](docs/screenshots/ui-classification.png)

More screens: [list with one ticket](docs/screenshots/ui-list.png), [create form](docs/screenshots/ui-create-form.png), [details of a ticket that is not classified](docs/screenshots/ui-details.png).

## 🧪 How to run tests

From `homework-2/`:

```bash
uv run pytest --cov                    # backend: 525 tests, coverage gate 86% (branches included)
npm --prefix frontend test             # UI: 131 tests, coverage gate 86% of lines
uv run ruff check .                    # Python lint
uv run ruff format --check .           # Python format
npm --prefix frontend run lint         # UI lint
```

| Part | Tests | Lines | Branches |
|---|---|---|---|
| Backend (`src/ticket_system`) | 525 | 100% | 100% |
| UI (`frontend/src`) | 131 | 100% | 97.5% |

[![Backend test coverage, 100%](docs/screenshots/test_coverage.png)](docs/screenshots/test_coverage.png)

The screenshot is from 2026-11-30, with 522 tests; three were added later. Phase 2 at the time: [tests](docs/screenshots/phase-2-tests.png), [Postman run](docs/screenshots/phase-2-postman.png).

The full output is in [docs/coverage-report.md](docs/coverage-report.md). `uv run pytest tests/test_performance.py --no-cov -rP` prints the benchmark medians. The files and what they cover: [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md).

## 📁 Project structure

```
homework-2/
├── README.md, HOWTORUN.md, TASKS.md
├── pyproject.toml, uv.lock
├── src/ticket_system/
│   ├── app.py               # create_app(): builds the app
│   ├── config.py            # the only module that reads environment variables
│   ├── models.py            # enums and validation rules (Ticket, TicketCreate, ...)
│   ├── store.py             # in-memory store with one lock
│   ├── errors.py, details.py, openapi.py   # one error shape (400 instead of 422)
│   ├── limits.py            # request body limit
│   ├── logs.py              # logging to stderr
│   ├── routes/              # health, tickets, imports, query, ui
│   ├── services/            # tickets, importer, classifier, keywords, decisions
│   └── parsers/             # csv_parser, json_parser, xml_parser
├── frontend/                # React + Vite UI; dist/ is the build (not in git)
│   └── src/                 # App.jsx, api/client.js, components/, validation.js, tests next to code
├── tests/
│   ├── test_*.py            # API, model, import, classification, integration, performance, UI serving, demo
│   └── fixtures/            # sample_tickets.{csv,json,xml}, invalid/, email_cases.json
├── demo/                    # run.sh, seed.py, sample-requests.http
├── postman/                 # collection and local environment
└── docs/                    # plans, coverage report, UI checklist, guides, memory notes, screenshots
```

## 🗂️ Sample data

Three files with sample tickets are in `tests/fixtures/`:

| File | Tickets |
|---|---|
| `sample_tickets.csv` | 50 |
| `sample_tickets.json` | 20 |
| `sample_tickets.xml` | 30 |

`demo/run.sh` imports all three with classification (100 tickets). `tests/fixtures/invalid/` holds 20 broken files (truncated, wrong encoding, entity expansion, and so on) used by the import tests, and you can upload them in the UI to see the errors.

Because the files are imported with classification, a filter result depends on the classifier. For example, `category=technical_issue&priority=high` finds 6 tickets after `demo/run.sh`, but `category=billing_question&priority=urgent` finds none: no sample ticket has both. Create one to try the filter.

## 📚 Documentation

| Document | Content |
|---|---|
| [HOWTORUN.md](HOWTORUN.md) | Install, run, try the API and the UI, test, troubleshoot |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | Endpoints, parameters, answers and errors |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Modules, data flow, decisions |
| [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) | Test files, fixtures, how to run, manual checks, benchmarks |
| [TASKS.md](TASKS.md) | The assignment |
| [docs/product-execution-plan.md](docs/product-execution-plan.md) | Product plan: requirements, decisions, phases |
| [docs/technical-implementation-plan.md](docs/technical-implementation-plan.md) | Technical plan: stack, contracts, architecture decisions, tasks |
| [docs/coverage-report.md](docs/coverage-report.md) | Test counts and coverage output |
| [docs/ui-checklist.md](docs/ui-checklist.md) | Manual UI checks at 375 px and 1280 px |
| [docs/memory-setup.md](docs/memory-setup.md) | Memory plugin: setup, use, recall, experiments |
| [docs/memory-export.md](docs/memory-export.md) | The memory entries saved on purpose |

## 🤖 How AI was used

### Which model wrote which document

| Document | Written by | Tool |
|---|---|---|
| README, HOWTORUN | Claude Sonnet 5.5 | Claude Code subagent |
| [API_REFERENCE](docs/API_REFERENCE.md) | mai-code-2-flash (Microsoft), chosen by Copilot's `auto` mode | GitHub Copilot CLI 1.0.114 |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Claude Opus 5.5; critique: Grok 4.5 (xAI) | Claude Code; grok.com |
| [TESTING_GUIDE](docs/TESTING_GUIDE.md) | Claude Haiku 5.5 | Claude Code subagent |

Claude Opus 5.5 wrote this section, then checked all documents against the code and the running product and corrected them. It ran the documented commands and rendered the diagrams.

### Context-Model-Prompt in practice

Each kind of work got the context it needed and no more, a model that fits, and a prompt with a role, limits and a required result.

| Work | Context | Model | Prompt (shortened; * translated from Ukrainian) | Why |
|---|---|---|---|---|
| Planning | TASKS.md, the homework-1 repository | Claude Opus 5.5, plan mode | * "Make a plan for homework-2. What matters to me: what we can reuse from the first homework, what has to be new because the task asks for it, and what I should watch to learn to work with memory." | A wrong plan costs the most, so the strongest model; the goals are in the prompt |
| Plan review | Only TASKS.md and the two plans, in a new session; memory forbidden | Claude Opus 5.5 | "Act as an independent Senior Software Architect and Product Reviewer. [...] D1–D22 are decided: do not reopen them unless they contradict TASKS.md. [...] Do not use claude-mem or other memory: it holds the author's reasoning. Do not edit any files. For each finding give: ID, severity, location, problem, concrete fix." ([screenshot](docs/screenshots/plan-review-prompt.png)) | The reviewer must not share the author's assumptions |
| Implementation | One phase of the plans, two or three memory entries, the code | Claude Opus 5.5 | `/phase 3`: a [skill](../.claude/skills/phase/SKILL.md) with fixed steps: recall, implement, test, review, fix, stop before the commit | A repeated process belongs in a skill and not in a prompt typed each time |
| Code review | The uncommitted diff, TASKS.md and the plans; none of the author's reasoning | Claude Opus 5.5, separate [subagent](../.claude/agents/branch-reviewer.md) without edit rights on code | "homework: homework-2, phase: 5, cycle: 1, report_path: ..." | Independence, and a time limit of 10 minutes after one review took 48 |
| Documentation | The code first, the plans second | A different model per document | "Where a document and the code disagree, the code is right; list every disagreement [...] Do not guess: leave out what you cannot find." | A smaller model is enough when the facts are in the code and every example is run afterwards |
| Architecture critique | Only ARCHITECTURE.md, no code; the decided limits named as closed | Grok 4.5 (xAI), a vendor that wrote nothing else here | "Give at most 8 findings, most important first. [...] Separate 'the document is unclear or inconsistent' from 'the design is risky'. [...] Say so if a finding is a guess about the code. Do not praise and do not rewrite the document." ([answer, screenshot](docs/screenshots/phase-6-grok-critique.png)) | Shows where the text alone misleads a reader; each finding was checked against the code before it was used |
| Memory recall | Nothing but claude-mem, in a new session | Claude Opus 5.5 | * "Do not read files. Which plan documents do we use for homework-2? Answer only from memory and give the claude-mem record IDs." ([screenshot](docs/screenshots/memory-recall-new-session.png)) | Shows what memory really knows, with sources |

### What AI got wrong, and how it became visible

| Mistake | Found by |
|---|---|
| The API_REFERENCE author wrote that it took its examples from the running application, though it had no permission to run anything; a confidence was impossible and one field was called server-owned that clients set | Running every example against the server |
| The TESTING_GUIDE author replaced the recorded benchmark medians by one run on a busy machine | Comparing with the technical plan |
| The HOWTORUN author advised `LOG_LEVEL=WARNING` to hide decisions, which are always logged | Starting the server with it |
| A diagram in ARCHITECTURE did not render (a `;` in a message) | Rendering every diagram |
| The architecture diagrams showed parsers and services answering the client directly, though `errors.py` does it | The critique by Grok |
| Grok said that creating, importing and overriding are serialised by classification under the lock; only the auto-classify endpoint is. It also reported a broken table cell that does not exist | Comparing with the code and the file |
| A new concurrency test failed on correct code in about half of the runs | Repeating the suite |
| Memory kept an entry about a plan that no longer existed ([screenshot](docs/screenshots/memory-recall-new-session.png)) | Comparing memory with the repository |

### Learning moments

[![Learning moment in a chat](docs/screenshots/learning-moments.png)](docs/screenshots/learning-moments.png)

I asked Claude Code to point out important moments during the work, so that I could learn better. Such a block is marked with 🎓.

## 🧠 Memory plugin

Project knowledge was kept between chats with [claude-mem](https://github.com/thedotmack/claude-mem), a memory plugin for Claude Code.

1. **Install:** `/plugin marketplace add thedotmack/claude-mem`, then `/plugin install claude-mem`, and restart; `claude plugin list` shows it as enabled ([screenshot](docs/screenshots/mem-plugin-active.png)).
2. **Save:** at the end of a phase, decisions with their reasons and pitfalls with their fixes, after approval. The ticket model and the endpoint map are not copied from the plans; some entries repeat a decision together with its pitfall.
3. **Recall:** each phase starts by searching memory and comparing the result with the repository, which wins. A new chat continued the work without the project being pasted again ([transcript excerpt](docs/memory-setup.md#recall-in-later-sessions)). Two more answered from memory with entry IDs: which plans apply ([screenshot](docs/screenshots/memory-recall-new-session.png)) and which of two contradicting entries holds ([screenshot](docs/screenshots/memory-stale-entry.png)).
4. **Commit:** the plugin's database stays on the machine, because it also holds prompts, local paths and other projects. The [export](docs/memory-export.md) has the 13 entries saved on purpose ([screenshot](docs/screenshots/memory-entries.png)).

Setup for a teammate, transcript excerpts and experiments with memory: [docs/memory-setup.md](docs/memory-setup.md).

## ⚠️ Known limitations

From section 13 of the [technical plan](docs/technical-implementation-plan.md):

- Data is in memory and lost on restart; one process only; the last write wins.
- No authentication, rate limiting or pagination.
- No duplicate detection.
- Historical dates are not imported. A file or body with server-owned fields such as `id` or `created_at` is rejected (a CSV with such columns as a whole, JSON and XML per record).
- Reserved email domains are invalid.
- Classification knows English keywords only and does not understand negation: "non-critical" counts as "critical".
- The UI has no link to a single ticket (no router).

<div align="center">

*This project was completed as part of the AI-Assisted Development course.*

</div>
