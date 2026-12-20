# Security Report: Bug 001

Status: FAIL

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 0 |
| HIGH | 1 |
| MEDIUM | 0 |
| LOW | 0 |
| INFO | 2 |

The search query is still built by string interpolation, so the SQL injection described as Problem 3 in `bug-context.md` is **not fixed**, and private notes can be read through search.

`fix-summary.md` says all changes were applied, but the current code does not match it: none of the three reported problems is fixed. The other two are functional, not security, problems: `src/notes.py:37` still computes `page * limit`, and `src/app.py:94-97` still returns 200 for a note that does not exist. The existing tests do not cover any of the three, so passing tests do not show that they are fixed.

This was a review of the source only. The app and the tests were not run.

## Findings

### 1. HIGH: SQL injection in note search

- **Location:** `src/notes.py:55` (input enters at `src/app.py:101`, passed on at `src/app.py:106`)
- **Problem:** `q` is inserted into the SQL text with an f-string. The only checks on it are non-empty and at most 200 characters (`src/app.py:102-105`), neither of which prevents injection.
- **Exploitation:** send `GET /notes/search?q=%25'%20OR%201=1%20--` (decoded: `%' OR 1=1 --`). The query becomes:

  ```sql
  SELECT * FROM notes WHERE is_private = 0 AND title LIKE '%%' OR 1=1 --%' ORDER BY id
  ```

  `OR 1=1` bypasses the `is_private = 0` filter and `--` comments out the rest, so every note is returned, including private ones. This breaks the rule in `src/app.py:4`. A `UNION SELECT` can also read other tables in the database, such as `sqlite_master`.
- **Why HIGH, not CRITICAL:** the app is single-user and binds to `127.0.0.1` (`src/app.py:3`, `src/app.py:113`). The injection is in a `SELECT`, and `sqlite3`'s `execute()` runs only one statement, so it exposes data but cannot be extended with a statement that changes it.
- **Remediation:** bind the value as a parameter:

  ```python
  rows = db.execute(
      "SELECT * FROM notes WHERE is_private = 0 AND title LIKE ? ORDER BY id",
      (f"%{query}%",),
  )
  ```

  Add a regression test that searches for `%' OR 1=1 --` with a private note stored and expects it not to be returned.

### 2. INFO: The `Host` header is not restricted

- **Location:** `src/app.py:64-65`
- **Problem:** the app has no accounts and sets no `TRUSTED_HOSTS`, so it answers requests for any host name. Binding to localhost is its only protection.
- **How it could be exploited:** in a DNS rebinding attack, a malicious site points its own host name at `127.0.0.1`, and the browser then treats the API as same-origin. This depends on the browser allowing it, and was not tested.
- **Remediation:** optional hardening, outside the scope of this bug: set `app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]`.

### 3. INFO: An update without `is_private` makes a private note public

- **Location:** `src/app.py:49`, `src/app.py:95-96`, `src/notes.py:47`
- **Problem:** `is_private` defaults to `False` on `PUT` as well as on `POST`. Updating a private note with only `{"title": "..."}` makes it public, and it then appears in the list and in search.
- **How it could be exploited:** there is no attacker path, since the only user is the owner, and full replacement is normal for `PUT`. The risk is accidental disclosure.
- **Remediation:** optional, as it changes API behavior outside the scope of this bug: require `is_private` on `PUT`, or keep the stored value when it is missing.

## Checks

| Category | Result | Evidence |
|---|---|---|
| Injection | **FAIL**: search is injectable (finding 1). The create, list and update queries are parameterized. | `src/notes.py:55`; safe: `src/notes.py:28-31`, `src/notes.py:38-41`, `src/notes.py:46-49` |
| Hardcoded secrets | PASS: none. Only the database path and port are configured, through the environment. | `src/app.py:112-113` |
| Insecure comparisons | PASS: not applicable. The app compares no passwords, tokens or other secrets. | `src/app.py:3`, `src/app.py:29-60` |
| Missing validation | PASS: types, lengths and ranges are checked for the body, paging, note ID and search query. Validation does not replace the parameter binding missing in finding 1. | `src/app.py:29-39`, `src/app.py:42-60`, `src/app.py:93`, `src/app.py:102-105` |
| Unsafe dependencies | PASS, with a limit: Flask is the only direct runtime dependency, and all third-party packages are locked to PyPI. No vulnerability database was queried. | `pyproject.toml:6`, `uv.lock:33-35` (Flask 3.1.3), `uv.lock:270-272` (Werkzeug 3.1.9) |
| XSS | PASS: every response, including 400 and 404 errors, is JSON. No HTML is rendered from user input. | `src/app.py:79`, `src/app.py:85`, `src/app.py:91`, `src/app.py:97`, `src/app.py:106` |
| CSRF | PASS: there are no cookies or sessions, and writes need a JSON content type, which a cross-site form cannot send and which triggers a CORS preflight the app does not approve. See finding 2 for the DNS rebinding case. | `src/app.py:43-45` |

## References

- `context/bugs/001/fix-summary.md`
- `context/bugs/001/bug-context.md`
- `src/app.py`
- `src/notes.py`
- `tests/test_app.py`
- `pyproject.toml`
- `uv.lock` (package names, versions and sources only)
