# agents.md: Virtual Card Controls

Guidelines for any AI coding agent that implements [specification.md](specification.md). The specification says **what** to build; this file says **how to behave** while building it. If the two disagree, stop and ask. Do not pick a winner silently.

---

## 1. Project in one paragraph
A small service that lets ops/compliance staff and the fraud system **stop a risky virtual card** (a *hold*), lets cardholders freeze their card and set spending limits, and keeps an append-only audit trail. PostgreSQL is the system of record. A Redis read store serves payment authorization. A hold is acknowledged only once authorization can read it.

## 2. Tech stack (assumed)
| Area | Choice |
|---|---|
| Language | Python 3.12+, type hints everywhere, `mypy --strict` clean |
| Web | FastAPI, Pydantic v2 models for every request and response |
| Data | PostgreSQL 16 via SQLAlchemy 2 (sync or async, one style per module), Alembic migrations |
| Read store | Redis 7; writes only through the compare-and-set script in `stores/read_store.py` |
| Tests | pytest, pytest-cov (branch coverage gates), hypothesis for property tests, testcontainers for PostgreSQL/Redis in integration tests |
| Lint/format/types | ruff (lint + format), mypy |
| Money | `decimal.Decimal` in code, integer minor units in storage |

Do not add a dependency that is not in this table without asking.

## 3. Domain rules (never break these)
1. **A card with any active hold is never authorizable.** Derived status: `BLOCKED` > `FROZEN` > `ACTIVE`.
2. **Any change that affects authorization (hold, lift, freeze, unfreeze, limits) is acknowledged only after authorization can read it from the Redis primary.** If the Redis write fails after the PostgreSQL commit, return `503 enforcement-pending`, never success. Never read from a replica.
3. **No cardholder action removes or weakens a hold.**
4. **The fraud system places holds; it never lifts them.** A fraud hold is lifted only when a `compliance_officer` who is not the requester approves (four-eyes).
5. **Unreadable control state means decline** (fail closed).
6. **Every state change (including system-driven ones such as a lift-request expiry) and every rejected state-changing request that passed authentication writes exactly one audit record, in the same transaction.** Run domain checks before any write and audit a rejected attempt in its own transaction, so a rollback never erases it. Rate-limited (`429`) and no-op requests go to metrics, not the audit. The audit log is append-only.
7. **The cardholder never sees a hold's reason, source or note.** Use the neutral wording "blocked by the bank, contact support".
8. **Limits:** optional, > 0, ≤ 1,000,000.00, per transaction ≤ daily ≤ monthly, in the card's currency. This service does not count spend; authorization does.

## 4. Data handling and security
- **Never** accept, store, log or emit a PAN, CVV, expiry date or full card number, not even in tests. Use `card_` IDs only. Test data must not contain 13–19 digit numbers that pass the Luhn check.
- **Never log** hold notes, tokens, JWT contents or personal data. Logs are structured JSON with `correlation_id`, `card_id`, action and outcome.
- Hold `reason_code` and `note` are **restricted**: staff endpoints only, never in metrics labels, events for non-staff consumers or error messages.
- Secrets come from the environment or the secret manager at runtime; never commit `.env` files, keys or real credentials.
- Validate every input with Pydantic at the edge; reject unknown fields (`extra="forbid"`).

## 5. Money, IDs, time
- Amounts in the API: decimal **strings** plus an ISO 4217 currency code (`"250.00"`, `"EUR"`). Reject extra decimals; **never round**. **Never use `float`** for money.
- Storage: `BIGINT` minor units. Conversion only in `domain/money.py`.
- IDs: prefixed ULIDs (`card_`, `hold_`, `lreq_`, `aud_`) from `domain/ids.py`. Never auto-increment IDs in the API.
- Time: UTC, RFC 3339, server-assigned. Never trust a client timestamp.

## 6. Writes, errors, concurrency
- **Every POST and PUT requires `Idempotency-Key`.** Same key + same body → replay the stored response (24 h). Same key + different body → `422 idempotency-key-reuse`. A `503 enforcement-pending` is stored as pending: on retry, re-check the sync and return the endpoint's success response once synced.
- Prefer idempotent designs: a repeated fraud signal returns the existing hold (`200`, audited as `reconfirmed`).
- State changes lock the `card_controls` row. `PUT /limits` requires `If-Match: <version>` (stale → `409`, missing → `428`); freeze and unfreeze do not use `If-Match`.
- Check in this order: role → four-eyes → request state and expiry.
- Errors are RFC 9457 `application/problem+json` with a stable `type` (see `errors.py`). Another customer's card → `404`, not `403`.
- Do not catch broad exceptions to "keep going". Fail the request and let the error handler map it.

## 7. Code style
- Layers: `api/` (HTTP only) → `services/` (transactions, orchestration) → `domain/` (pure rules, no I/O) → `stores/` (persistence). Never import upward.
- Pure functions in `domain/`; no framework, database or Redis imports there.
- Names: `snake_case` functions, `PascalCase` classes, domain words from the spec (`hold`, `lift_request`, `user_frozen`, `compliance_officer`). No abbreviations like `usr`, `amt`.
- One public function per behaviour; docstrings say which `MO-n` / `INV-n` it serves when it enforces one.
- Small functions; no comments that restate the code.

## 8. Testing and verification
- **Test first.** For each task: write the failing test from the task's acceptance criteria, make it pass, then refactor.
- Every acceptance-criteria line in [specification.md](specification.md) maps to at least one test; name tests after the behaviour (`test_unfreeze_with_active_hold_stays_blocked`).
- Unit tests for `domain/` need no database and run in < 1 s total; 100 % branch coverage for `domain/state.py`, `domain/limits.py`, `domain/money.py`.
- Integration tests use real PostgreSQL and Redis (testcontainers), not mocks of them.
- Property tests (hypothesis) for money conversion and limit validation.
- Security tests: no-sensitive-data log scan, role-matrix test, four-eyes test.
- A task is done only when its checks pass **and** you have run the full test suite and lint locally. Report what you ran and the result. Never claim a pass you did not see.

## 9. How to treat edge cases
- Look up the edge case table in the specification **before** coding a flow. If a case you meet is not in it, stop and ask; do not invent behaviour.
- When in doubt between safe and convenient, choose safe: decline, keep the hold, return an error.
- Concurrency is part of the edge cases: add a race test whenever two actors can change the same card.
- Partial failures must never look like success to the caller (rule 2).

## 10. Boundaries: do not build
No authorization engine, no spend counters or ledger, no PAN or token vault, no login or identity provider, no UI, no notifications, no broker infrastructure beyond the outbox relay. If a task seems to need one, stop and ask.
