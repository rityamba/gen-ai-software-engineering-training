# Bug 001: Codebase research

Status: PASS

## Summary

| Problem | Route | Root cause |
|---|---|---|
| 1. First page of the list is missing notes | `GET /notes` (`src/app.py:87`) | `src/notes.py:37` |
| 2. Updating a missing note succeeds | `PUT /notes/<note_id>` (`src/app.py:93`) | `src/notes.py:46-49`, `src/app.py:96-97` |
| 3. Search exposes private notes | `GET /notes/search` (`src/app.py:99`) | `src/notes.py:55` |

## Findings

### Problem 1: The first page of the list is missing notes

**Request path:** `src/app.py:87-88` (route) → `src/app.py:89-90` (read `page` and `limit`) → `src/app.py:91` → `notes.list_notes` (`src/notes.py:36`) → query at `src/notes.py:38-41`.

**Root cause:** `src/notes.py:37`

```python
    offset = page * limit
```

**Why:** Page numbers start at 1, and `read_int_arg` rejects values below 1 (`src/app.py:37-38`). The offset formula skips `page` full pages rather than `page - 1`. For `page=1&limit=2` the offset is 2, so the query at `src/notes.py:39` skips `Note 1` and `Note 2` and returns `Note 3` and `Note 4`.

### Problem 2: Updating a note that does not exist succeeds

**Request path:** `src/app.py:93-94` (route) → `src/app.py:95` (validate the body) → `src/app.py:96` → `notes.update_note` (`src/notes.py:45`) → query at `src/notes.py:46-49`.

**Root cause:** `src/notes.py:46-49`

```python
    db.execute(
        "UPDATE notes SET title = ?, body = ?, is_private = ? WHERE id = ?",
        (title, body, is_private, note_id),
    )
```

together with `src/app.py:96-97`

```python
        notes.update_note(get_db(), note_id, **note)
        return jsonify(id=note_id, **note)
```

**Why:** For id 999 the `UPDATE` matches no rows, which SQLite does not treat as an error. `update_note` discards the cursor, so the affected row count is never checked, and it returns nothing (`src/notes.py:45-50`). The route has no existence check and no 404 path. It builds the response from the URL id and the request body, so the client gets status 200 and a note that is not stored.

### Problem 3 (security): Search exposes private notes

**Request path:** `src/app.py:99-100` (route) → `src/app.py:101` (read `q`) → `src/app.py:102-105` (empty and length checks only) → `src/app.py:106` → `notes.search_notes` (`src/notes.py:53`) → query at `src/notes.py:54-56`.

**Root cause:** `src/notes.py:55` (SQL injection)

```python
        f"SELECT * FROM notes WHERE is_private = 0 AND title LIKE '%{query}%' ORDER BY id"
```

**Why:** `q` is interpolated directly into the SQL text. With `q` = `%' OR 1=1 --` the statement becomes:

```sql
SELECT * FROM notes WHERE is_private = 0 AND title LIKE '%%' OR 1=1 --%' ORDER BY id
```

The quote in the input closes the `LIKE` string. `AND` binds tighter than `OR`, so the condition is `(is_private = 0 AND title LIKE '%%') OR 1=1`, which is true for every row, including `Secret`. The `--` comments out the rest of the statement, including `ORDER BY id`.

## References

| Location | What is there |
|---|---|
| `src/app.py:37-38` | Range check: integer arguments must be at least 1 |
| `src/app.py:87-88` | `GET /notes` route and handler |
| `src/app.py:89-90` | Reads `page` and `limit` |
| `src/app.py:91` | Calls `notes.list_notes` |
| `src/app.py:93-94` | `PUT /notes/<note_id>` route and handler |
| `src/app.py:95` | Validates the request body |
| `src/app.py:96-97` | Calls `update_note`, returns the input as the response |
| `src/app.py:99-100` | `GET /notes/search` route and handler |
| `src/app.py:101` | Reads `q` |
| `src/app.py:102-105` | Empty and length checks on `q` |
| `src/app.py:106` | Calls `notes.search_notes` |
| `src/notes.py:36` | `list_notes` definition |
| `src/notes.py:37` | Offset calculation |
| `src/notes.py:38-41` | List query and parameters |
| `src/notes.py:39` | List SQL with `LIMIT ? OFFSET ?` |
| `src/notes.py:45-50` | `update_note`, no row count check |
| `src/notes.py:46-49` | `UPDATE` statement and parameters |
| `src/notes.py:53` | `search_notes` definition |
| `src/notes.py:54-56` | Search query execution |
| `src/notes.py:55` | SQL built with an f-string |
