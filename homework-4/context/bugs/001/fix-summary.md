# Fix Summary: Bug 001, Notes API returns wrong results and exposes private notes

Status: PASS

## Changes Made

Line numbers refer to the files after all changes.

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

**Test result** (`uv run pytest -q`): `15 passed in 0.04s`

### 2. Updating a note that does not exist succeeds

Both edits were applied together, then the tests were run once.

**Edit 2a. File:** `src/notes.py`, lines 45-51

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

**Edit 2b. File:** `src/app.py`, lines 96-98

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

**Test result** (`uv run pytest -q`): `15 passed in 0.04s`

### 3. Search exposes private notes (SQL injection)

**File:** `src/notes.py`, lines 55-58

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

**Test result** (`uv run pytest -q`): `15 passed in 0.04s`

## Overall Status

All three changes were applied as written. None were skipped. The final test result is `15 passed in 0.04s`.

The manual checks below were not run.

## Manual Verification

Run `./demo.sh`, which checks all three problems against public notes `Note 1` to `Note 5` and a private note `Secret`. Check each result:

| Problem | Request | Expected result |
|---|---|---|
| 1 | `GET /notes?page=1&limit=2` | Status 200 with `Note 1` and `Note 2` |
| 2 | `PUT /notes/999` with `{"title": "New title"}` | Status 404 with `{"error": "note not found"}`, nothing stored |
| 3 | `GET /notes/search?q=%25%27%20OR%201%3D1%20--` (`q` is `%' OR 1=1 --`) | Status 200 with `[]`, so `Secret` is not returned |

## References

- Plan: `context/bugs/001/implementation-plan.md`
- Changed: `src/notes.py`
- Changed: `src/app.py`
