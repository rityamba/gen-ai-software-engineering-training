---
name: unit-tests-FIRST
description: Defines the FIRST principles that every generated unit test must satisfy.
---

# FIRST Unit Tests

| Principle | Rule | In this project |
|---|---|---|
| **Fast** | The whole suite runs in seconds. | Use the Flask test client. No running server, network calls or `sleep`. |
| **Independent** | Tests pass in any order and alone. | Each test creates its own data through the `client` fixture, which gives it a new database. |
| **Repeatable** | The result is the same on every run and machine. | No current time, random values or files outside `tmp_path`. |
| **Self-validating** | The test itself decides pass or fail. | Assert exact values. No `print` and no manual checking. |
| **Timely** | Tests are written together with the change. | Cover only the changed code, and cover every change. |

## A test must be able to fail

A test that also passes on the broken code proves nothing. For each change:

- include at least one test that would fail on the "before" code from the fix summary;
- before asserting that something is absent, make sure that it was created and that the result is not empty for another reason.

## Checklist

Check each test against all five principles before finishing, and record the result in the test report.
