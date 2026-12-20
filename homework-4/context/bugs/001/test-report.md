# Test Report: Bug 001, Notes API

Status: PASS

## Summary

16 new test cases were added. The whole suite passes: 31 tests (15 existing, 16 new). No bugs were found in `src/` by these tests.

## Tests

All tests are in `tests/generated/test_bug_001.py`. The "Fails before?" column is based on reasoning about the "before" code in the fix summary. The tests were not run against that code.

| Test | Change covered | Fails before? |
|---|---|---|
| `test_first_page_starts_with_first_note` | 1: offset | Yes, the first two notes are skipped |
| `test_default_paging_returns_first_ten_notes` | 1: default page and limit | Yes, only `Note 11` is returned |
| `test_last_partial_page_and_page_past_the_end` | 1: page boundaries | Yes, page 2 is empty |
| `test_private_notes_do_not_take_places_on_a_page` | 1: offset counts public notes only | Yes, page 1 returns `Note 2` |
| `test_update_missing_note_returns_404_and_changes_nothing[0]` | 2: `rowcount`, 404 | Yes, returns 200 |
| `test_update_missing_note_returns_404_and_changes_nothing[999]` | 2: reported problem | Yes, returns 200 |
| `test_update_missing_note_returns_404_and_changes_nothing[9223372036854775807]` | 2: largest accepted id | Yes, returns 200 |
| `test_update_with_unchanged_values_succeeds` | 2: a matched row with no new values is not a 404 | No, guards the new branch |
| `test_update_private_note_succeeds` | 2: private note is not a 404 | No, guards the new branch |
| `test_search_injection_does_not_expose_private_notes[%' OR 1=1 --]` | 3: reported problem | Yes, `Secret` is returned |
| `test_search_injection_does_not_expose_private_notes[' OR is_private = 1 --]` | 3: injection | Yes, notes are returned |
| `test_search_injection_does_not_expose_private_notes[' UNION SELECT * FROM notes --]` | 3: injection | Yes, notes are returned |
| `test_search_treats_sql_characters_as_text['']` | 3: single quote | Yes, SQL syntax error |
| `test_search_treats_sql_characters_as_text[Bob's]` | 3: apostrophe in a normal word | Yes, SQL syntax error |
| `test_search_treats_sql_characters_as_text["quoted"]` | 3: double quotes | No, edge case |
| `test_search_treats_sql_characters_as_text[; DROP TABLE notes]` | 3: statement separator | No, edge case |

## FIRST Check

| Principle | How the tests satisfy it |
|---|---|
| **Fast** | Flask test client only, no server, network or `sleep`. The suite ran in 0.11s. |
| **Independent** | Each test creates its own notes through the `client` fixture, which uses a new database. No shared state. |
| **Repeatable** | No time or random values. The only file is the database under `tmp_path`. |
| **Self-validating** | Every test asserts exact status codes, titles or bodies. No output needs manual checking. |
| **Timely** | The tests cover only the three changes of this fix, and each change has tests that should fail on the old code. |

Tests that assert something is absent create it first: the injection tests store a private note, and the missing-update test checks that the existing note is still found.

## Test Run

Command:

```
uv run pytest -q
```

Output:

```
...............................                                          [100%]
31 passed in 0.11s
```

## References

- Tests: `tests/generated/test_bug_001.py`
- Existing tests and fixture: `tests/test_app.py`, `tests/conftest.py`
- Covered code: `src/notes.py` (`list_notes`, `update_note`, `search_notes`), `src/app.py` (`update_note` route)
- Fix summary: `context/bugs/001/fix-summary.md`
