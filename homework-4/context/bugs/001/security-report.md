# Security Report: Bug 001, Notes API returns wrong results and exposes private notes

Status: PASS

## Summary

| Severity | Findings |
|---|---|
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 1 |
| LOW | 1 |
| INFO | 1 |

The SQL injection in search is fixed: the search text is now a bound parameter, and the `is_private = 0` filter can no longer be bypassed through `q`. The three changes add no new vulnerabilities. The findings below concern code that the fix did not change and are outside the scope of bug 001.

This is a review of the code only. No tests or requests were run, and the dependencies were not checked against a vulnerability database.

## Findings

### 1. MEDIUM: The `Host` header is not checked

- **Location:** `src/app.py:64-65`
- **Problem:** the app does not set `TRUSTED_HOSTS`, so it answers requests for any host name. Binding to `127.0.0.1` (`src/app.py:114`) does not stop requests made by the user's own browser, and there is no login.
- **How it can be exploited:** through DNS rebinding. The user opens a malicious site while the app is running, and the site's domain is then switched to resolve to `127.0.0.1`. If the browser does not block the request, the page counts as same-origin with the app. It can then read public notes, create notes, and overwrite any note, including private ones, by guessing sequential ids. It cannot read the existing content of private notes, because no route returns it.
- **Remediation:** set `app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]` in `create_app`. Flask 3.1 supports this setting.

### 2. LOW: An update without `is_private` makes a private note public

- **Location:** `src/app.py:48-49`, used by the update at `src/app.py:95-96`
- **Problem:** `read_note()` is shared by create and update. If `is_private` is missing, it defaults to `False`, and the update stores that value. A missing `body` is likewise stored as an empty string.
- **How it can be exploited:** no attacker is needed. `PUT /notes/<id>` with `{"title": "New title"}` on a private note removes its private flag, and the new title then appears in the list and in search. The old body is erased rather than exposed. The response does show `is_private: false`.
- **Remediation:** require `is_private` and `body` on update, or keep the stored values when they are missing. Either option changes the API behavior, so it needs a separate decision.

### 3. INFO: `%` and `_` act as wildcards in search

- **Location:** `src/notes.py:56-57`
- **Problem:** the search text is bound safely, but `LIKE` still treats `%` and `_` as wildcards. A search for `%` returns every public note.
- **How it can be exploited:** it cannot be used to reach private notes, because `is_private = 0` always applies. It only affects the accuracy of results.
- **Remediation:** optional. Escape `%`, `_` and the escape character in the search text, and add an `ESCAPE` clause.

## Checks

| Category | Result | Evidence |
|---|---|---|
| Injection | Pass. All queries that take user input use bound parameters | `src/notes.py:29`, `src/notes.py:39`, `src/notes.py:47`, `src/notes.py:56-57` |
| Hardcoded secrets | Pass. None found; the configuration holds only a database path and a port | `src/app.py:65`, `src/app.py:113-114` |
| Insecure comparisons | Not applicable. The app compares no passwords, tokens or other secrets | `src/app.py:1-115` |
| Missing validation | Findings 1 and 2. Types, lengths and ranges are otherwise checked for the body, `page`, `limit`, `q` and the note id | `src/app.py:29-39`, `src/app.py:42-60`, `src/app.py:93`, `src/app.py:102-106` |
| Unsafe dependencies | No problem visible. Versions are locked and come from PyPI; known vulnerabilities were not looked up | `pyproject.toml:6`, `pyproject.toml:9`, `uv.lock:33-35`, `uv.lock:270-272` |
| XSS | Pass. Every route and the 400 and 404 handlers return JSON, not HTML | `src/app.py:79`, `src/app.py:85`, `src/app.py:91`, `src/app.py:98`, `src/app.py:107` |
| CSRF | Pass for ordinary cross-site requests. Writes need a JSON content type, which triggers a CORS preflight that the app does not approve. DNS rebinding avoids this protection, see finding 1 | `src/app.py:43-45`, `src/app.py:81`, `src/app.py:93` |

## References

Changed files, read in full:

- `src/app.py`
- `src/notes.py`

Other files:

- `context/bugs/001/fix-summary.md`
- `context/bugs/001/bug-context.md`
- `pyproject.toml`
- `uv.lock` (package names, versions and sources only)
- `tests/test_app.py` (searched for update and `is_private` cases only)
