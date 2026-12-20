# Bug 001: Verified research

Status: PASS

## Verification Summary

- **Result:** PASS
- **Quality level:** EXCELLENT
- **Correct claims:** 32 of 32 (100%): 25 references, 4 snippets, 3 root causes
- **Coverage:** all 3 reported problems are covered

Each distinct `file:line` location counts as one claim, even if the research repeats it. Claims were checked by reading the current source. The app and tests were not run.

## Verified Claims

### References

| # | Location | Claim | Evidence in the source |
|---|---|---|---|
| 1 | `src/app.py:37-38` | Integer arguments below 1 are rejected | `if not 1 <= value <= maximum:` then `abort(400, ...)` |
| 2 | `src/app.py:87` | `GET /notes` route | `@app.get("/notes")` |
| 3 | `src/app.py:87-88` | Route and handler | Decorator and `def list_notes():` |
| 4 | `src/app.py:89-90` | Reads `page` and `limit` | Two `read_int_arg` calls |
| 5 | `src/app.py:91` | Calls `notes.list_notes` | `return jsonify(notes.list_notes(get_db(), page, limit))` |
| 6 | `src/app.py:93` | `PUT /notes/<note_id>` route | `@app.put(f"/notes/<int(max={MAX_NOTE_ID}):note_id>")`; the research omits the converter |
| 7 | `src/app.py:93-94` | Route and handler | Decorator and `def update_note(note_id):` |
| 8 | `src/app.py:95` | Validates the body | `note = read_note()` |
| 9 | `src/app.py:96` | Calls `notes.update_note` | `notes.update_note(get_db(), note_id, **note)` |
| 10 | `src/app.py:96-97` | Calls `update_note`, returns the input | The call, then `return jsonify(id=note_id, **note)` |
| 11 | `src/app.py:99` | `GET /notes/search` route | `@app.get("/notes/search")` |
| 12 | `src/app.py:99-100` | Route and handler | Decorator and `def search_notes():` |
| 13 | `src/app.py:101` | Reads `q` | `query = request.args.get("q", "")` |
| 14 | `src/app.py:102-105` | Empty and length checks only | `if not query.strip()` and `if len(query) > MAX_QUERY_LENGTH`, each with `abort(400, ...)` |
| 15 | `src/app.py:106` | Calls `notes.search_notes` | `return jsonify(notes.search_notes(get_db(), query))` |
| 16 | `src/notes.py:36` | `list_notes` definition | `def list_notes(db, page, limit):` |
| 17 | `src/notes.py:37` | Offset calculation | `offset = page * limit` |
| 18 | `src/notes.py:38-41` | List query and parameters | `rows = db.execute(` to `)` |
| 19 | `src/notes.py:39` | List SQL | Ends with `LIMIT ? OFFSET ?` |
| 20 | `src/notes.py:45` | `update_note` definition | `def update_note(db, note_id, title, body, is_private):` |
| 21 | `src/notes.py:45-50` | No row count check, returns nothing | Body is only `db.execute(...)` and `db.commit()` |
| 22 | `src/notes.py:46-49` | `UPDATE` statement and parameters | `db.execute(` to `)` |
| 23 | `src/notes.py:53` | `search_notes` definition | `def search_notes(db, query):` |
| 24 | `src/notes.py:54-56` | Search query execution | `rows = db.execute(` to `)` |
| 25 | `src/notes.py:55` | SQL built with an f-string | f-string containing `LIKE '%{query}%'` |

### Snippets

| # | Location | Evidence in the source |
|---|---|---|
| 26 | `src/notes.py:37` | Exact match |
| 27 | `src/notes.py:46-49` | Exact match |
| 28 | `src/app.py:96-97` | Exact match |
| 29 | `src/notes.py:55` | Exact match |

### Root causes

| # | Problem | Evidence in the source |
|---|---|---|
| 30 | 1. First page of the list is missing notes | `page * limit` gives offset 2 for `page=1&limit=2`. The query orders by `id`, so it skips `Note 1` and `Note 2` and returns `Note 3` and `Note 4`, as reported. |
| 31 | 2. Updating a missing note succeeds | An `UPDATE` with no matching id changes no rows and raises no error. `update_note` discards the cursor, and the handler always returns the URL id and the input with status 200, as reported. |
| 32 | 3. Search exposes private notes | `query` goes into the SQL text unescaped. The reported input yields the SQL shown in the research. `AND` binds tighter than `OR`, so `OR 1=1` matches every row, including `Secret`, as reported. |

## Discrepancies Found

None

## Research Quality Assessment

**Level: EXCELLENT.** Accuracy is 100% (32 of 32 claims), all three root causes are correct, and every problem in the bug report is covered. This meets the minimum level of GOOD for planning a fix.

## References

| Problem | Root cause location | What is there |
|---|---|---|
| 1. First page of the list is missing notes | `src/notes.py:37` | Offset calculated as `page * limit` |
| 2. Updating a missing note succeeds | `src/notes.py:46-49` | `UPDATE` result discarded, so a missing row goes unnoticed |
| 2. Updating a missing note succeeds | `src/app.py:96-97` | Handler returns the input with status 200 without an existence check |
| 3. Search exposes private notes | `src/notes.py:55` | User input interpolated into the SQL text (SQL injection) |
