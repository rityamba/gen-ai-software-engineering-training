# Verified research: Bug 001, Notes API returns wrong results and exposes private notes

Status: PASS

## Verification Summary

- **Result:** PASS
- **Quality level:** GOOD
- **Correct claims:** 26 of 27 (96.3%)
- **Root causes:** 3 of 3 correct
- **Coverage:** all 3 reported problems are covered

Verified by reading `src/app.py` and `src/notes.py`. The app, `demo.sh` and the tests were not run.

**How claims were counted:** 20 references, 4 snippets and 3 root causes. A reference repeated with the same location and meaning counts once. The conflicting location given for Problem 3 counts separately.

## Verified Claims

| # | Type | Claim | Evidence in the source |
|---|------|-------|------------------------|
| 1 | Reference | `src/app.py:37` rejects integers out of range | `if not 1 <= value <= maximum:`, followed by `abort(400, ...)` on line 38 |
| 2 | Reference | `src/app.py:76-79` is the JSON handler for 400 and 404 | Two `@app.errorhandler` decorators and `handle_error`, which returns `jsonify(error=...)` |
| 3 | Reference | `src/app.py:87` is the `GET /notes` route | `@app.get("/notes")` |
| 4 | Reference | `src/app.py:89-90` reads `page` and `limit` | Two `read_int_arg` calls |
| 5 | Reference | `src/app.py:91` calls `notes.list_notes` | `return jsonify(notes.list_notes(get_db(), page, limit))` |
| 6 | Reference | `src/app.py:93-94` is the `PUT /notes/<note_id>` route | `@app.put(...)` and `def update_note(note_id):` |
| 7 | Reference | `src/app.py:95` validates the body | `note = read_note()` |
| 8 | Reference | `src/app.py:96` calls `notes.update_note` | `notes.update_note(get_db(), note_id, **note)` |
| 9 | Reference | `src/app.py:96-97` is the update followed by an unconditional success response | No condition between the call and the `return` |
| 10 | Reference | `src/app.py:97` returns the submitted data | `return jsonify(id=note_id, **note)` |
| 11 | Reference | `src/app.py:99-100` is the `GET /notes/search` route | `@app.get("/notes/search")` and `def search_notes():` |
| 12 | Reference | `src/app.py:101` reads `q` | `query = request.args.get("q", "")` |
| 13 | Reference | `src/app.py:102-105` checks `q` for blank text and length | `if not query.strip()` and `if len(query) > MAX_QUERY_LENGTH`, where the maximum is 200 (line 16) |
| 14 | Reference | `src/app.py:106` calls `notes.search_notes` | `return jsonify(notes.search_notes(get_db(), query))` |
| 15 | Reference | `src/notes.py:37` calculates the offset | `offset = page * limit` |
| 16 | Reference | `src/notes.py:38-41` is the list query | `SELECT ... LIMIT ? OFFSET ?` with `(limit, offset)` |
| 17 | Reference | `src/notes.py:46-49` is the `UPDATE` whose result is discarded | The return value of `db.execute(...)` is not assigned |
| 18 | Reference | `src/notes.py:54-56` executes the search query | `rows = db.execute(...)` |
| 19 | Reference | `src/notes.py:55` builds the search SQL (Summary and References sections) | f-string containing `'%{query}%'` |
| 20 | Snippet | Problem 1, offset calculation | Matches `src/notes.py:37` |
| 21 | Snippet | Problem 2, `UPDATE` statement | Matches `src/notes.py:46-49` |
| 22 | Snippet | Problem 2, route code | Matches `src/app.py:96-97` |
| 23 | Snippet | Problem 3, search SQL | Matches `src/notes.py:55` |
| 24 | Root cause | Problem 1: the offset treats page numbers as starting at 0 | `page=1&limit=2` gives offset 2, which skips `Note 1` and `Note 2` and returns `Note 3` and `Note 4` |
| 25 | Root cause | Problem 2: a missing row is never detected | `update_note` ignores the cursor and returns nothing, and the route never checks that the note exists, so it answers 200 |
| 26 | Root cause | Problem 3: SQL injection through `q` | `query` is interpolated without binding. The reported input makes the condition `(is_private = 0 AND title LIKE '%%') OR 1=1`, which matches every row |

## Discrepancies Found

| # | Type | Where in the research | Claimed value | Actual value | Effect on the fix |
|---|------|-----------------------|---------------|--------------|-------------------|
| 1 | Reference | Problem 3, "Root cause" line | `src/notes.py:45` | `src/notes.py:55` | Line 45 is `def update_note(...)`, which belongs to Problem 2. Following it would lead to the wrong function. The effect is low because the snippet, the explanation and the Summary and References sections all identify line 55. |

## Research Quality Assessment

**Level: GOOD**

- **Accuracy:** 26 of 27 claims are correct (96.3%), above the 80% required for GOOD.
- **Root causes:** all three explanations follow from the code and account for the reported symptoms.
- **Coverage:** every problem in the bug report is covered, so the WEAK cap does not apply.
- **Why not EXCELLENT:** that level requires 100% accuracy, and one line reference is wrong.

GOOD is the minimum level for planning a fix, so planning can proceed with the references below.

## References

| Problem | Root cause location | What is there |
|---------|---------------------|---------------|
| 1. The first page is missing notes | `src/notes.py:37` | `offset = page * limit` |
| 2. Updating a missing note succeeds | `src/notes.py:46-49` | `UPDATE` whose result is discarded |
| 2. Updating a missing note succeeds | `src/app.py:96-97` | Success response without an existence check |
| 3. Search exposes private notes | `src/notes.py:55` (not `:45`) | Search SQL built by interpolating `query` |
