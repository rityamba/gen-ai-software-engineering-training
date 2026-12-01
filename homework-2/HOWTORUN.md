# ▶️ How to Run the application

All commands below are run from the `homework-2/` directory.

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs Python 3.13 (the project needs 3.13 or newer) and the dependencies from `uv.lock`.
- Node.js and npm, to build the UI. Developed on Node.js 26.
- macOS, Linux or WSL for `demo/run.sh` (it is a bash script).
- Optional, to send the sample requests: VS Code with the **REST Client** extension (`humao.rest-client`), or `curl`, or the Postman app or Postman CLI.

Check:

```bash
uv --version
node -v
npm -v
```

## Quick start

```bash
demo/run.sh
```

It does this, in order:

1. Installs the Python dependencies (`uv sync --locked`).
2. Installs the UI dependencies (`npm ci`) if they are missing or outdated.
3. Builds the UI into `frontend/dist`.
4. Starts the API on `127.0.0.1`, which also serves the UI.
5. Waits up to 10 seconds until `GET /health` answers.
6. Imports `sample_tickets.xml`, `.json` and `.csv` from `tests/fixtures/` with classification: 30 + 20 + 50 = 100 tickets.

Then open `http://127.0.0.1:8000/` for the UI. Press `Ctrl+C` to stop.

| Setting | Meaning |
|---|---|
| `PORT=8080 demo/run.sh` | Listen on another port (default 8000) |
| `LOG_LEVEL=DEBUG demo/run.sh` | Log level: `DEBUG`, `INFO` (default), `WARNING` or `ERROR` |
| `demo/run.sh --no-seed` | Start with an empty store |
| `demo/run.sh --help` | Show the usage |

The script stops with a message if the port is already used or `uv` or `npm` is missing. The server writes one line per classification decision whatever `LOG_LEVEL` is, so the seeding prints 100 lines.

## Run the API manually

Use this to run the API with the built UI, without sample data:

```bash
uv sync
npm --prefix frontend ci
npm --prefix frontend run build
uv run uvicorn ticket_system.app:create_app --factory --port 8000
```

Open `http://localhost:8000/`. The interactive API docs are at `http://localhost:8000/docs`. To load the sample tickets into the running server, in a second terminal:

```bash
uv run python demo/seed.py            # default http://127.0.0.1:8000
uv run python demo/seed.py http://127.0.0.1:8080
```

If `frontend/dist` does not exist, the API still starts, but `/` is an unknown route.

## UI development mode

Two terminals. The Vite dev server proxies `/tickets` and `/health` to the API, and the proxy expects the API on **port 8000** (set in `frontend/vite.config.js`).

Terminal 1, the API:

```bash
uv run uvicorn ticket_system.app:create_app --factory --port 8000
```

Terminal 2, the UI:

```bash
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open the address Vite prints (`http://localhost:5173/`). Changes to files in `frontend/src` reload at once. Load sample data with `uv run python demo/seed.py` if you want it. If the API runs on another port, change `API` in `frontend/vite.config.js`.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` (any case). Another value stops the start with an error. Classification decisions are always logged at INFO. |
| `PORT` | `8000` | Read by `demo/run.sh` only. When you start uvicorn yourself, use `--port`. |

The API reads no other variables.

## Try the API

Start the product with `demo/run.sh` first. The expected results below assume its 100 sample tickets.

### REST Client (VS Code)

Open `demo/sample-requests.http` and click **Send Request** above each request, from the top. It has requests for health, listing, filters, create, classify, update, import (CSV, JSON, XML), delete and errors. The base URL is `http://127.0.0.1:8000` (change `@baseUrl` at the top for another port).

### curl

```bash
# health
curl http://127.0.0.1:8000/health

# list, with filters
curl "http://127.0.0.1:8000/tickets?category=technical_issue&priority=high"

# create a ticket and classify it
curl -X POST "http://127.0.0.1:8000/tickets?auto_classify=true" \
  -H "Content-Type: application/json" \
  -d '{"customer_id":"CUST-2001","customer_email":"jo.smith@example.com","customer_name":"Jo Smith","subject":"Login problem","description":"I cannot access my account: the login page rejects my password."}'

# import a file
curl -X POST "http://127.0.0.1:8000/tickets/import?auto_classify=true" \
  -F "file=@tests/fixtures/sample_tickets.csv"

# get, classify again, delete (use an id from the answers above)
curl http://127.0.0.1:8000/tickets/<id>
curl -X POST http://127.0.0.1:8000/tickets/<id>/auto-classify
curl -X DELETE http://127.0.0.1:8000/tickets/<id>
```

### Postman app

Import `postman/support-tickets-api.postman_collection.json` and `postman/local.postman_environment.json`, select the environment "Support Tickets API - Local" (`baseUrl` is `http://localhost:8000`) and run the collection. It has tests for each request.

### Postman CLI

```bash
postman collection run postman/support-tickets-api.postman_collection.json \
  -e postman/local.postman_environment.json
```

To run it against another port: add `--env-var baseUrl=http://127.0.0.1:8080`. The run works on an empty or a seeded server and leaves a few tickets behind. Without `postman login` the run works too; its results are not published.

## What to try in the UI

Open `http://127.0.0.1:8000/` after a fresh start of `demo/run.sh`: restart it if you tried the API first, because the numbers below are those of the 100 sample tickets. The checks in [docs/ui-checklist.md](docs/ui-checklist.md) are a longer list.

1. **List and filters:** pick a category and a priority. Try Technical issue and High (6 tickets). Try Billing question and Urgent: no sample ticket has both, so you see "No tickets match these filters." Use Clear filters.
2. **Create:** New ticket, tick "Classify automatically", subject "Refund asap", description "I want a refund for the last invoice, please." The details show Billing question, High, with the confidence and the reasoning.
3. **Edit:** change the category; it shows "Manual" and the suggestion stays. Use Classify to get "Automatic" again.
4. **Validate:** submit a form with the email "bad" and a short description. Each field shows its message and no request is sent.
5. **Import:** upload `tests/fixtures/sample_tickets.json`, then a broken file such as `tests/fixtures/invalid/truncated.xml` ("Nothing was imported" and the reason).
6. **Delete:** Delete asks for confirmation; Escape cancels.

## Tests

```bash
uv run pytest --cov                    # backend, 522 tests, gate 86%
uv run pytest tests/test_ticket_api.py --no-cov   # one file
npm --prefix frontend test             # UI, 131 tests, gate 86% of lines
uv run ruff check .                    # lint
uv run ruff format --check .           # format
npm --prefix frontend run lint         # UI lint
```

`uv run pytest --cov` takes about 35 seconds; the performance tests are most of it. Tests start their own app and do not need a running server. More: [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) and [docs/coverage-report.md](docs/coverage-report.md).

## Stopping

- `demo/run.sh` or uvicorn in a terminal: press `Ctrl+C`.
- A server in the background: `kill <pid>` with its process id. To find the one on a port: `lsof -i :8000`.

All data is in memory. **It is lost on every restart**; start again with `demo/run.sh` to get the sample tickets back.

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| `Port 8000 is already in use` | Another service answers on that port. Stop it, or `PORT=8001 demo/run.sh`. |
| `uv is required` or `Node.js with npm is required` | Install them (see Prerequisites). |
| `/` returns 404 Not Found | `frontend/dist` is missing. Run `npm --prefix frontend run build` and restart the API. |
| In dev mode the UI shows "Cannot reach the server" | The API is not running on port 8000. Start it (see UI development mode). |
| `LOG_LEVEL must be one of: DEBUG, INFO, WARNING, ERROR` | Fix the value of `LOG_LEVEL`. |
| Filtering by `billing_question` and `urgent` finds nothing | Expected: no sample ticket has both. Create one. |
| `uv sync --locked` fails | `uv.lock` does not match `pyproject.toml`; run `uv lock`, or use `uv sync`. |
| `npm ci` fails | Use a current Node.js; delete `frontend/node_modules` and retry. |
| A tool shows 400 for an unknown query parameter | By design: the API rejects unknown and repeated query parameters. |
