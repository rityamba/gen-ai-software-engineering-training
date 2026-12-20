# Implementation Plan: Bug 001, Notes API returns wrong results and exposes private notes

Status: PASS

## Overview

| # | Problem | Files |
|---|---|---|
| 1 | The first page of the list is missing notes | `src/notes.py` |
| 2 | Updating a note that does not exist succeeds | `src/notes.py`, `src/app.py` |
| 3 | Search exposes private notes (SQL injection) | `src/notes.py` |

Line numbers refer to the files before any change. The changes do not add or remove lines above a later edit in `src/notes.py`, except that change 2 adds one line at line 51, which moves the code for change 3 down by one line. Match on the "before" code.

## Changes

### 1. First page of the list is missing notes

**File:** `src/notes.py`, line 37

Before:

```python
    offset = page * limit
```

After:

```python
    offset = (page - 1) * limit
```

**Reason:** Page numbers start at 1, so page 1 must have offset 0. `read_int_arg` already rejects `page` below 1, so the offset cannot be negative.

### 2. Updating a note that does not exist succeeds

Apply both edits together.

**Edit 2a. File:** `src/notes.py`, lines 45-50

Before:

```python
def update_note(db, note_id, title, body, is_private):
    db.execute(
        "UPDATE notes SET title = ?, body = ?, is_private = ? WHERE id = ?",
        (title, body, is_private, note_id),
    )
    db.commit()
```

After:

```python
def update_note(db, note_id, title, body, is_private):
    cursor = db.execute(
        "UPDATE notes SET title = ?, body = ?, is_private = ? WHERE id = ?",
        (title, body, is_private, note_id),
    )
    db.commit()
    return cursor.rowcount > 0
```

**Reason:** `rowcount` is 0 when no row has the id. It is 1 when the row exists, even if the new values equal the old ones.

**Edit 2b. File:** `src/app.py`, lines 96-97

Before:

```python
        notes.update_note(get_db(), note_id, **note)
        return jsonify(id=note_id, **note)
```

After:

```python
        if not notes.update_note(get_db(), note_id, **note):
            abort(404, "note not found")
        return jsonify(id=note_id, **note)
```

**Reason:** A missing note must give status 404. The existing error handler at `src/app.py:76-79` turns `abort(404, ...)` into a JSON error. Body validation still runs first, so an invalid body still gives 400.

### 3. Search exposes private notes

**File:** `src/notes.py`, lines 54-56

Before:

```python
    rows = db.execute(
        f"SELECT * FROM notes WHERE is_private = 0 AND title LIKE '%{query}%' ORDER BY id"
    )
```

After:

```python
    rows = db.execute(
        "SELECT * FROM notes WHERE is_private = 0 AND title LIKE ? ORDER BY id",
        (f"%{query}%",),
    )
```

**Reason:** A bound parameter is always treated as data, so the input cannot change the SQL. `%` and `_` in the input still act as `LIKE` wildcards, as before. They only widen the match among public notes, so they are not escaped.

## Test Command

```bash
uv run pytest -q
```

## Manual Verification

Run `./demo.sh`, which checks all three problems against public notes `Note 1` to `Note 5` and a private note `Secret`.

| Problem | Request | Expected result |
|---|---|---|
| 1 | `GET /notes?page=1&limit=2` | Status 200 with `Note 1` and `Note 2` |
| 2 | `PUT /notes/999` with `{"title": "New title"}` | Status 404 with `{"error": "note not found"}`, nothing stored |
| 3 | `GET /notes/search?q=%25%27%20OR%201%3D1%20--` (`q` is `%' OR 1=1 --`) | Status 200 with `[]`, so `Secret` is not returned |
