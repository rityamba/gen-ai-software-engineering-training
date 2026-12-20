# Bug 001: Notes API returns wrong results and exposes private notes

Three problems reported against the notes API. All of them are reproducible every time. `./demo.sh` starts the app with sample data and shows all three.

Sample data: public notes `Note 1` to `Note 5`, then a private note `Secret`.

## Problem 1: The first page of the list is missing notes

- **Request:** `GET /notes?page=1&limit=2`
- **Expected:** `Note 1` and `Note 2`. Page numbers start at 1.
- **Actual:** `Note 3` and `Note 4`.

## Problem 2: Updating a note that does not exist succeeds

- **Request:** `PUT /notes/999` with the body `{"title": "New title"}`
- **Expected:** status 404 with a JSON error. Nothing is stored.
- **Actual:** status 200 with a note in the response, although nothing is stored.

## Problem 3 (security): Search exposes private notes

- **Request:** `GET /notes/search?q=...`, where `q` is `%' OR 1=1 --`
- **Expected:** search never returns private notes, whatever text is entered.
- **Actual:** all notes are returned, including `Secret`.

## Scope

- Fix only these three problems. Keep the rest of the API behavior unchanged.
- Run the tests with `uv run pytest -q`.
