# CLAUDE.md: homework-3 (Virtual Card Controls)

Rules for Claude Code in this folder. Details live in [agents.md](agents.md); the requirements live in [specification.md](specification.md). Read both before writing code.

## Always
- Work one task (`T-n`) at a time, in the order of the specification. Name the task and the `MO-n` it serves before starting.
- Test first: write the failing test from the task's acceptance criteria, then the code.
- Keep the layering: `api/` → `services/` → `domain/` → `stores/`. `domain/` stays pure (no I/O).
- Money: `Decimal` in code, minor units in storage, decimal strings in the API. Reject, never round.
- Every POST and PUT: `Idempotency-Key`. Every state change: one audit record in the same transaction.
- Errors: RFC 9457 problem+json with a stable `type`.
- Finish a task by running `pytest` and `ruff check`, and report the real output.

## Never
- Never use `float` for money.
- Never put a PAN, CVV, expiry or Luhn-valid 13–19 digit number in code, tests, logs, fixtures or commits.
- Never log hold notes, tokens or personal data.
- Never show a hold's reason or source to a cardholder.
- Never return success for a change (hold, lift, freeze, limits) that authorization cannot read yet from the Redis primary (`503 enforcement-pending`).
- Never let the fraud system lift a hold, or the requester approve their own lift.
- Never mock PostgreSQL or Redis in integration tests.
- Never add a dependency, endpoint or table that the specification does not list. Ask instead.
- Never build what agents.md §10 excludes (authorization engine, spend counters, PAN vault, login, UI, notifications).

## FinTech-safe defaults
When the specification is silent: decline rather than approve, keep a hold rather than lift it, return an error rather than guess, and ask the user before inventing behaviour.

## Naming
Domain words from the specification: `hold`, `lift_request`, `user_frozen`, `compliance_officer`, `fraud_system`. Test names describe behaviour: `test_<situation>_<expected_outcome>`.
