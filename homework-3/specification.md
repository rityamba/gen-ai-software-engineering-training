# Virtual Card Controls Specification

> Ingest the information from this file, implement the Low-Level Tasks, and generate the code that will satisfy the High and Mid-Level Objectives. Follow [agents.md](agents.md) while doing so.

| | |
|---|---|
| **Feature** | Holds, cardholder freeze and spending limits for already issued virtual cards |
| **Primary driver** | Let the bank stop a risky card fast and provably |
| **Stack (assumed)** | Python 3.12+, FastAPI, PostgreSQL 16, Redis 7, pytest |
| **Status** | Ready for implementation. Validated in Step 5 (29 gaps found by a T-1 spike and two review lenses; all resolved in this version) |

## Contents
1. [High-level objective](#1-high-level-objective)
2. [Stakeholders and roles](#2-stakeholders-and-roles)
3. [Mid-level objectives](#3-mid-level-objectives)
4. [Non-functional and policy requirements](#4-non-functional-and-policy-requirements)
5. [Implementation notes](#5-implementation-notes)
6. [Card and hold state model](#6-card-and-hold-state-model)
7. [Edge cases and failure modes](#7-edge-cases-and-failure-modes)
8. [Verification](#8-verification)
9. [Context](#9-context)
10. [Low-level tasks](#10-low-level-tasks)
11. [Traceability matrix](#11-traceability-matrix)

---

## 1. High-level objective
**Objective:** A hold placed on an issued virtual card by ops/compliance staff or the fraud system stops every new authorization on that card within seconds, cannot be bypassed by the cardholder, and leaves a complete audit trail. Cardholders can also freeze their card and set spending limits themselves.

**Scope boundary:** controls on already issued virtual cards only. Issuance and KYC, PAN handling, the transaction list, spend counting, disputes, notifications and card closure are out of scope.

## 2. Stakeholders and roles

| Role | Who | Identity | Can |
|---|---|---|---|
| `cardholder` | End-user | Customer JWT, own cards only | Freeze and unfreeze, set limits, view own status and limits (never a hold's reason or source) |
| `ops_agent` | Ops staff | Staff JWT | Place a hold; lift a human-placed hold, including one they placed; request the lift of a fraud hold (with a reason) and withdraw their own request; view holds and audit |
| `compliance_officer` | Compliance staff | Staff JWT | Everything `ops_agent` can, plus approve or reject (with a reason) a fraud-hold lift request made by someone else |
| `fraud_system` | Automated fraud detection | mTLS service identity | Place a hold only |
| `authorization` | Payment authorization service | Read-only Redis credential | Read control snapshots |
| `auditor` | Internal audit | Staff JWT | Read audit only |

## 3. Mid-level objectives

| ID | Objective (observable outcome) |
|---|---|
| **MO-1** | **Ops hold stops payments.** An `ops_agent` or `compliance_officer` can place a hold. The service acknowledges it only once authorization can read it; from then on every new authorization on the card is declined. |
| **MO-2** | **Fraud system holds automatically.** The `fraud_system` can place holds; a repeated signal never creates a duplicate; the fraud system can never lift or request the lift of a hold. |
| **MO-3** | **Holds are released only with the right people.** A card stays blocked while any hold is active. A human-placed hold is lifted by one `ops_agent` or `compliance_officer` with a reason. A fraud hold is lifted only after a lift request is approved by a `compliance_officer` who is not the requester. The requester may withdraw the request; a rejection needs another `compliance_officer` and a reason; a new fraud signal cancels an open request; unapproved requests expire after 24 h. |
| **MO-4** | **Every change is provable.** Every state change and every rejected state-changing attempt is written to an append-only, tamper-evident audit trail in the same transaction, and staff can page through a card's audit trail. |
| **MO-5** | **Cardholder self-service.** The cardholder can view their card's status and limits, freeze and unfreeze it, and set per-transaction, daily and monthly limits. No cardholder action removes or weakens a hold. |
| **MO-6** | **Fail closed, visibly.** If authorization cannot read a card's control state it declines, and every such failure is measured and alerted on. |

How each objective is verified: [Section 8](#8-verification).

## 4. Non-functional and policy requirements

### 4.1 Invariants
| ID | Invariant |
|---|---|
| INV-1 | A card with at least one active hold is never authorizable. |
| INV-2 | Any change that affects authorization (hold, lift, freeze, unfreeze, limits) is acknowledged only after authorization can read it from the Redis primary. |
| INV-3 | No cardholder action removes or weakens a hold. |
| INV-4 | The fraud system can place but never lift holds. A fraud hold is lifted only by an approved lift request whose approver is a `compliance_officer` different from the requester. |
| INV-5 | Every state change, including system-driven ones such as a lift-request expiry, and every rejected state-changing request that passed authentication writes exactly one audit record in the same database transaction. Domain checks run before any write, and a rejected attempt is audited in its own transaction, so rolling back the refused change never erases its audit record. Rate-limited requests (`429`) and no-op requests (EC-23) are counted in metrics, not audited. |
| INV-6 | Unreadable control state means decline (fail closed). |
| INV-7 | No PAN, CVV or expiry date ever enters the service, its logs, events or test data. |
| INV-8 | The cardholder never sees a hold's reason, source or note. |

### 4.2 Performance and reliability (assumed targets)
All numbers are **assumed targets**, chosen for a mid-size issuer; they are to be confirmed with real traffic.

| ID | Target | Why it is reasonable |
|---|---|---|
| NFR-1 | Hold acknowledgement → first declined authorization ≤ 2 s p99 | Card-testing attacks fire many attempts per second; a 2 s window limits losses to a handful of attempts and is achievable with write-through. |
| NFR-2 | Control check on the authorization path: Redis read ≤ 5 ms p99, end-to-end check inside authorization ≤ 15 ms p99 | The card network gives the issuer a total budget of a few hundred ms; the control check must take only a small slice of it. |
| NFR-3 | 2,000 control reads/s sustained, 10,000/s burst | Assumed peak for a mid-size issuer; one Redis primary handles it with headroom. |
| NFR-4 | Cardholder API p95 ≤ 300 ms, p99 ≤ 800 ms | Interactive mobile UX; users repeat taps if it feels stuck, which creates duplicate requests. |
| NFR-5 | Hold placement API p99 ≤ 1 s | Two durable writes plus Redis; still feels instant to an ops agent under investigation. |
| NFR-6 | Audit visible ≤ 5 s after a change; per-card audit page p95 ≤ 1 s for cards with up to 10,000 records; cursor pagination, 50 per page by default, 200 max | Investigations start right after an action; cursors keep pages stable while new records arrive. |
| NFR-7 | Rate limits: cardholder 10 control changes per card per minute; fraud system 200 requests/s per client; `429` with `Retry-After` | Stops scripted toggling and protects the service from a runaway fraud client. |
| NFR-8 | Availability per 30 days: read path 99.99 %, write API 99.95 % | A read-path outage declines every payment (INV-6), so it needs the stricter target. |
| NFR-9 | Zero audit loss; Redis rebuilt from PostgreSQL ≤ 5 min into a new keyspace that is swapped in atomically, so no payment is declined because of a rebuild | Audit is regulatory evidence; the read store is disposable, but a fail-closed rebuild must not eat the NFR-8 budget (5 min > the 4.3 min a 99.99 % month allows). |

### 4.3 Security, privacy and audit policy
- **Authentication:** staff and customer JWTs validated against the identity provider; the fraud system uses mTLS. No login or token issuing in this service.
- **Authorization:** role checks per endpoint (Section 2); four-eyes enforced in the domain layer, not only in the API.
- **Data classification:** `card_id` = confidential. Every `reason_code` and `note` (on holds, lifts, lift requests and rejections) = restricted: staff only, never in cardholder responses, logs, metric labels or non-staff events. `reason_code` is an enum; `note` is free text ≤ 500 characters.
- **Logging:** structured JSON with `correlation_id`, `card_id`, action and outcome; never notes, tokens or personal data.
- **Audit:** append-only (INSERT-only database role); per-card hash chain with a sequence number; the chain head (`last_seq`, `last_hash`) is kept per card in `audit_heads`, updated in the same transaction, and a signed nightly checkpoint of all heads is exported to write-once (WORM) storage outside the database, so deleting the newest record is also detectable; retention ≥ 7 years (assumed, aligned with common banking record-keeping; confirm with compliance).
- **Secrets:** from the secret manager at runtime; never in the repository.

## 5. Implementation notes
- **Money:** API amounts are decimal strings plus ISO 4217 currency (`"250.00"`, `"EUR"`). Storage is `BIGINT` minor units. Extra decimals are rejected, never rounded. No `float` anywhere.
- **Limits:** each of per-transaction, daily and monthly is optional (null = no limit from this service), > 0, ≤ 1,000,000.00, with per-transaction ≤ daily ≤ monthly, in the card's currency. Spend totals are kept by authorization, not by this service.
- **IDs:** prefixed ULIDs (`card_`, `hold_`, `lreq_`, `aud_`); time-sortable; no meaning encoded; never auto-increment.
- **Time:** UTC, RFC 3339, server-assigned. The domain layer rejects naive (timezone-less) datetimes.
- **Card source:** a `card.issued` event from the issuing platform creates the `card_controls` row (with the card's currency and `version` 0). A card without a row is unknown → `404`.
- **Idempotency:** every mutating request (all `POST` and `PUT` endpoints) requires `Idempotency-Key`. Same key and body within 24 h → stored response replayed. Same key, different body → `422 idempotency-key-reuse`. A `503 enforcement-pending` is stored as *pending*, not final: a retry with the same key re-checks the sync and, once synced, returns that endpoint's success response (below) for the same resource, creating nothing new; while still unsynced it returns `503` again.
- **Success responses:** `201` + created resource for `POST .../holds` and `POST .../lift-requests`; `200` + resulting resource for lift, approve, reject, withdraw, freeze, unfreeze and `PUT .../limits`.
- **Fraud signal deduplication:** while a card has an active fraud hold, any new fraud signal (whatever its key or body) returns `200` with the existing hold, audited as `reconfirmed`, and cancels any open lift request on it (audited as `lift_request_cancelled_by_signal`). After a fraud hold is lifted, a new signal creates a new hold; there is no cool-down.
- **Write-through (INV-2):** applies to every change that affects authorization: hold, lift, freeze, unfreeze, limits. In one PostgreSQL transaction: lock the card row, write the change, the audit record and the outbox event, bump `version`. After commit: compare-and-set the snapshot on the Redis **primary** (written only if its version is newer). Only then answer. If Redis fails: `503 enforcement-pending` with the resource id; the reconciler finishes the sync. Authorization reads the primary, never a replica.
- **Lift requests:** a hold has 1..n lift requests (history kept), at most one `pending`. Actions address a request by `request_id`. A request expires when `now − requested_at > 24 h` (exactly 24 h is still valid); expiry is checked inline on every access and by the T-11 job. Approve, reject or withdraw on a request that is not `pending` → `409 lift-request-not-open`. A new request is allowed after a rejection, withdrawal or expiry. Requests, approvals and rejections each need a `reason_code` (+ optional note).
- **Error precedence:** role check → four-eyes → request state and expiry. Self-approval of an expired request is therefore a four-eyes violation (`403`).
- **No-op requests:** freezing a frozen card or unfreezing a card that is not frozen returns `200` with the current state; no version bump, no audit record.
- **Concurrency:** state changes take a row lock on `card_controls`. `If-Match: <version>` is required only on `PUT /cards/{card_id}/limits` (a read-modify-write of three values); stale → `409 stale-version`, missing → `428`. Freeze and unfreeze set an absolute state, so they need no `If-Match`; the row lock and the no-op rule (EC-23) keep them safe under concurrency.
- **Errors:** RFC 9457 `application/problem+json` with a stable `type`. 400 validation (field-level), 401, 428 (`If-Match` missing on limits), 403 (role or four-eyes), 404 (unknown card, or another customer's card), 409 (state conflict, stale version, expired request), 422 (idempotency key reuse), 429, 503 (enforcement pending or dependency down).
- **Endpoints:**

| Method and path | Role |
|---|---|
| `GET /cards/{card_id}/controls` | cardholder (own), ops roles |
| `POST /cards/{card_id}/freeze`, `POST /cards/{card_id}/unfreeze` | cardholder (own) |
| `PUT /cards/{card_id}/limits` (with `If-Match`) | cardholder (own) |
| `POST /cards/{card_id}/holds` | ops_agent, compliance_officer |
| `POST /fraud/cards/{card_id}/holds` | fraud_system |
| `GET /cards/{card_id}/holds` | ops roles |
| `POST /holds/{hold_id}/lift` (human-placed holds only) | ops_agent, compliance_officer |
| `POST /holds/{hold_id}/lift-requests` (fraud holds only) | ops_agent, compliance_officer |
| `POST /lift-requests/{request_id}/approve`, `.../reject` | compliance_officer (≠ requester) |
| `POST /lift-requests/{request_id}/withdraw` | the requester |
| `GET /cards/{card_id}/audit?cursor=&limit=` | ops roles, auditor |

- **Data model (PostgreSQL):** all timestamps `TIMESTAMPTZ`; IDs `TEXT` with the prefixes above; money `BIGINT` minor units.

| Table | Columns (type, constraint) |
|---|---|
| `card_controls` | `card_id` PK; `currency` CHAR(3) NOT NULL; `user_frozen` BOOL NOT NULL DEFAULT false; `limit_per_txn`, `limit_daily`, `limit_monthly` BIGINT NULL, each `> 0` and `≤ 100000000` minor units, CHECK per-txn ≤ daily ≤ monthly where both set; `version` BIGINT NOT NULL DEFAULT 0; `created_at`, `updated_at` |
| `holds` | `hold_id` PK; `card_id` FK → `card_controls`; `source` CHECK IN (`ops_user`, `fraud_system`); `placed_by` NOT NULL; `reason_code` NOT NULL; `note` ≤ 500 chars NULL; `status` CHECK IN (`active`, `lift_requested`, `lifted`); `placed_at`; `lifted_at`, `lifted_by`, `lift_reason_code`, `lift_note` NULL. Partial UNIQUE (`card_id`) WHERE `source = 'fraud_system' AND status <> 'lifted'` (one active fraud hold per card) |
| `lift_requests` | `request_id` PK; `hold_id` FK → `holds`; `requested_by`, `requested_at`, `reason_code` NOT NULL; `note` NULL; `status` CHECK IN (`pending`, `approved`, `rejected`, `withdrawn`, `cancelled`, `expired`); `decided_by`, `decided_at`, `decision_reason_code`, `decision_note` NULL. Partial UNIQUE (`hold_id`) WHERE `status = 'pending'` |
| `audit_log` | `audit_id` PK; `card_id` NOT NULL; `seq` BIGINT NOT NULL, UNIQUE (`card_id`, `seq`); `actor_type` CHECK IN (`cardholder`, `ops_user`, `fraud_system`, `system`); `actor_id`; `action`; `outcome` CHECK IN (`applied`, `rejected`); `before`, `after` JSONB; `reason_code` NULL; `correlation_id`; `occurred_at`; `prev_hash`, `hash` NOT NULL. INSERT and SELECT only for the application role |
| `audit_heads` | `card_id` PK; `last_seq`; `last_hash`; updated in the same transaction as each audit insert |
| `outbox` | `event_id` PK; `card_id`; `type`; `payload` JSONB; `created_at`; `published_at` NULL |
| `idempotency_keys` | PK (`caller_id`, `key`); `request_hash`; `state` CHECK IN (`in_progress`, `pending_enforcement`, `completed`); `response_code`, `response_body` JSONB, `resource_id` NULL; `expires_at` |

  Event `card_controls.changed` (payload): `event_id`, `card_id`, `version`, `change` (`hold_placed`, `hold_lifted`, `frozen`, `unfrozen`, `limits_changed`, ...), `blocked`, `frozen`, `limits`, `currency`, `occurred_at`, `correlation_id`. No reason, note, source or actor identity: consumers that need those read the audit API.

- **Agents must not build:** an authorization engine, spend counters, a PAN or token vault, login, UI, notifications, or broker infrastructure beyond the outbox relay.

## 6. Card and hold state model
Effective card status is derived, never stored: **BLOCKED** if any hold is active; otherwise **FROZEN** if `user_frozen`; otherwise **ACTIVE**. `user_frozen` is changed only by the cardholder.

```mermaid
stateDiagram-v2
  [*] --> Active: hold placed (ops user or fraud system)
  Active --> Lifted: ops user lifts (human-placed hold, reason required)
  Active --> LiftRequested: ops user requests lift (fraud hold)
  LiftRequested --> Lifted: different compliance_officer approves
  LiftRequested --> Active: rejected, withdrawn, expired after 24 h,\nor cancelled by a new fraud signal
  Lifted --> [*]
```

## 7. Edge cases and failure modes

| ID | Category | Situation | Expected behaviour (user-visible) | Audit / compliance | MO |
|---|---|---|---|---|---|
| EC-1 | Permission boundary | Cardholder unfreezes while a hold is active | `user_frozen` clears; status stays "blocked by the bank, contact support", no reason or source | Unfreeze audited; hold untouched | MO-5 |
| EC-2 | Concurrency | One of two active holds is lifted | Card stays `BLOCKED` until the other hold is lifted | Lift audited | MO-3 |
| EC-3 | Partial failure | PostgreSQL commit succeeds, Redis write fails (any change: hold, lift, freeze, limits) | `503 enforcement-pending` with the resource id; UI shows "pending"; a retry with the same key returns `201` with the same id once synced, creating nothing new | Hold and failed sync both recorded; alert if pending > 10 s | MO-1 |
| EC-4 | Permission boundary | Requester tries to approve their own lift request | `403 four-eyes-violation` | Rejected attempt audited; security metric incremented | MO-3 |
| EC-5 | Fraud-like pattern | Repeated fraud signal for a card with an active fraud hold | `200` with the existing hold; no new hold | Audited as `reconfirmed` | MO-2 |
| EC-6 | Fraud-like pattern | Fraud system holds > 1 % of active cards within 5 min | All holds stay; ops alerted | Burst alert recorded | MO-6 |
| EC-7 | Invalid limits | Negative, zero, over 1,000,000.00, too many decimals, per-transaction > daily, daily > monthly, wrong currency | `400` with field-level errors; old limits unchanged | Rejected change audited | MO-5 |
| EC-8 | Partial failure | Authorization cannot read the snapshot (Redis down, timeout, missing key) | Payment declined | Metric + alert (read errors > 0.1 % over 1 min) | MO-6 |
| EC-9 | Empty state | No limits set | `GET controls` shows each limit as `null` ("no limit"); this service imposes none | — | MO-5 |
| EC-10 | Empty state | Card has no audit records yet / no holds | `200` with an empty page / empty list, not `404` | — | MO-4 |
| EC-11 | Stale data | Cardholder sends limits with an outdated `If-Match` version | `409 stale-version`; client must reload | Rejected attempt audited | MO-5 |
| EC-12 | Concurrency | Two ops users place holds on the same card at the same moment | Both succeed as independent holds (row lock serializes them) | Two hold records, two audit records, in commit order | MO-1 |
| EC-13 | Concurrency | Cardholder freezes while ops places a hold | Both apply; status `BLOCKED`; result independent of order | Both audited | MO-1, MO-5 |
| EC-14 | Permission boundary | Cardholder requests another customer's card | `404` (never `403`, so card IDs cannot be probed) | `access_denied` audited on the target card | MO-5 |
| EC-15 | Abuse | Cardholder exceeds 10 control changes per minute | `429` with `Retry-After`; no change | Metric only (INV-5) | MO-5 |
| EC-16 | Stale data | Fraud-hold lift request not approved within 24 h (`now − requested_at > 24 h`) | Treated as expired on the next access, or by the expiry job, whichever comes first; hold stays active; a new request may be created | `lift_request_expired` audited (system actor) | MO-3 |
| EC-17 | Stale data | Compliance officer approves an expired request | `409 lift-request-expired`; hold stays | Rejected attempt audited | MO-3 |
| EC-18 | Concurrency | Second lift request while one is open for the same hold | `409` | Rejected attempt audited | MO-3 |
| EC-19 | Permission boundary | Fraud system calls a lift or lift-request endpoint | `403` | Rejected attempt audited | MO-2 |
| EC-20 | Invalid input | Hold for an unknown `card_id` | `404` | Logged with `correlation_id`; no card audit (no card) | MO-1, MO-2 |
| EC-21 | Fraud-like pattern | New fraud signal while a lift request on that fraud hold is open | Hold reconfirmed; open request cancelled; the approver gets `409 lift-request-not-open` | `reconfirmed` and `lift_request_cancelled_by_signal` audited | MO-2, MO-3 |
| EC-22 | Stale data | Approve, reject or withdraw a request that is approved, rejected, withdrawn, cancelled or expired | `409 lift-request-not-open`; nothing changes | Rejected attempt audited | MO-3 |
| EC-23 | Empty state | Freeze an already frozen card, or unfreeze a card that is not frozen | `200` with the current state; no version bump | Not audited (no state change) | MO-5 |
| EC-24 | Partial failure | Redis is rebuilt from PostgreSQL | Old snapshots keep serving until the new keyspace is swapped in; no decline caused by the rebuild | Rebuild start/end logged; drift metric | MO-6 |
| EC-25 | Permission boundary | Requester approves their own request after it expired | `403 four-eyes-violation` (four-eyes is checked before expiry) | Rejected attempt audited; security metric incremented | MO-3 |
| EC-26 | Fraud-like pattern | Fraud signal right after a fraud hold was lifted | New hold created (no cool-down) | New hold audited | MO-2 |

## 8. Verification

### 8.1 Per objective
| Objective | How we know it is met | Test categories | Review checkpoint |
|---|---|---|---|
| MO-1 | Place hold → reader on the Redis primary returns decline; EC-3, EC-12 reproduced; NFR-1 and NFR-5 measured | Unit (T-1), integration (T-8, T-9), performance (T-20) | Shadow-mode drift = 0 for 7 days before enforcement (shadow mode is built by the authorization team; see Section 9.1) |
| MO-2 | Duplicate signal creates no hold; lift attempts by the fraud system rejected | Integration (T-9, T-15), role matrix | Fraud team signs off the client contract |
| MO-3 | All state-model transitions; four-eyes; expiry; EC-2, EC-4, EC-16 to EC-18 | Unit (T-1), integration (T-10, T-11) | Compliance reviews a sample of lift trails |
| MO-4 | Every state change and every rejected attempt in the test suite has exactly one audit record; hash chain verifies; tampering detected; audit page meets NFR-6 | Integration (T-6, T-14), performance (T-20), reconciliation job (T-21) | **Reconciliation:** nightly job (T-21) compares state changes to audit records (must be equal); manual compliance review of 20 random trails per quarter |
| MO-5 | Freeze/unfreeze/limits work; EC-1, EC-7, EC-9, EC-11, EC-14, EC-15; NFR-4 measured | Unit (T-2), integration (T-12, T-13), performance (T-20) | — |
| MO-6 | Fault injection: Redis down → decline + alert; NFR-2, NFR-3 measured; NFR-8 tracked | Integration (T-8, T-16), performance (T-20), monitoring (T-18) | SLO dashboard reviewed monthly |

### 8.2 Requirements verified by monitoring, not tests
NFR-8 (availability) and the live part of NFR-6 (audit visible ≤ 5 s) are verified in production by SLO dashboards and synthetic probes (T-18), because a test suite cannot prove a 30-day availability figure.

### 8.3 Test fixtures
- Cards: one per status (`ACTIVE`, `FROZEN`, `BLOCKED` with a human hold, `BLOCKED` with a fraud hold, `BLOCKED` with both).
- Users: one per role, plus two different `compliance_officer`s for four-eyes tests.
- Limits: a valid set, each invalid combination from EC-7, and the all-null set.
- No Luhn-valid 13–19 digit numbers anywhere (INV-7).
- All timestamps timezone-aware UTC.

## 9. Context

### 9.1 Beginning context
| Item | State before work starts |
|---|---|
| Repository | New `card-controls` repository containing only this `specification.md`, [agents.md](agents.md) and [CLAUDE.md](CLAUDE.md) |
| Payment authorization | Exists; currently blocks cards through the card processor's back office (manual). The authorization team builds the shadow-mode comparison and the switch to the new Redis snapshot behind a feature flag (dependency, not a task here) |
| Issuing platform | Exists; publishes `card.issued` events with `card_id` and currency |
| Identity provider | Exists; issues customer and staff JWTs with roles `cardholder`, `ops_agent`, `compliance_officer`, `auditor` |
| Fraud system | Exists; produces risk signals; has an mTLS client certificate; no hold integration yet |
| PostgreSQL 16 | Shared cluster available; no schema for this service |
| Redis 7 | Primary + replica with Sentinel available; empty |
| Event bus | Exists; audit and analytics consumers subscribe to new topics |
| Secret manager, metrics and alerting stack | Exist |

### 9.2 Ending context
| Item | State after all tasks |
|---|---|
| Code | `card_controls/` with `main.py`, `errors.py`, `telemetry.py`, `api/` (cardholder, ops, fraud), `domain/` (state, money, limits, ids), `services/` (holds, lift_requests, cardholder_controls, audit), `stores/` (postgres, read_store, idempotency), `workers/` (reconciler, outbox_relay, lift_request_expiry, audit_reconciliation, card_issued_consumer) |
| Database | Migration `0001_initial` with the Section 5 data model: `card_controls`, `holds`, `lift_requests`, `audit_log` (INSERT-only role), `audit_heads`, `outbox`, `idempotency_keys`; nightly audit-head checkpoints in WORM storage |
| Redis | Generation pointer `ctl:active` (e.g. `g7`) and snapshot keys `ctl:{gen}:{card_id}` holding `{version, blocked, frozen, limits, currency}`; Lua scripts for compare-and-set write and for read (pointer + snapshot in one atomic script) |
| Events | `card_controls.changed` on the event bus via the outbox |
| Metrics and alerts | See the table below; SLO dashboards for NFR-6 and NFR-8 |
| Tests | `tests/unit`, `tests/integration`, `tests/perf` (with a results README) |
| Rollout | Feature flag per card program; ready for the authorization team's shadow mode |

**Metrics and alert thresholds**
| Metric | Alert when |
|---|---|
| `hold_enforcement_lag_seconds` (commit → Redis primary) | p99 > 1 s for 5 min, or any change pending > 10 s |
| `authz_control_read_errors_total` | > 0.1 % of reads over 1 min |
| `fraud_holds_placed` | > 1 % of **active cards** within 5 min, where active cards = `card_controls` rows whose derived status is not `BLOCKED`, recounted every minute |
| `reconciler_drift_total` | > 0 |
| `four_eyes_violations_total` | any |
| `lift_requests_expired_total` | informational (no alert) |
| `audit_reconciliation_mismatches` | > 0 |
| SLO burn rate (NFR-8 read path / write API) | 2 % of the monthly error budget used within 1 h |

## 10. Low-level tasks
Order is build order. Each task names the objectives it serves; its **Done when** list is the acceptance check (EARS wording).

### T-1 Hold state machine and derived card status
- **Prompt:** "Implement the hold and lift-request state machine and the derived card status from specification Section 6 as pure functions, test first."
- **File:** `card_controls/domain/state.py`, `tests/unit/test_state.py`
- **Function:** `derive_card_status`, `lift_hold`, `request_lift`, `approve_lift`, `reject_lift`, `withdraw_lift`, `expire_lift_request`
- **Details:** pure functions, no I/O; actors carry a role; human-placed vs fraud holds differ only in how they are lifted; error precedence and expiry rule from Section 5.
- **Serves:** MO-1, MO-2, MO-3, MO-5 · INV-1, INV-3, INV-4
- **Done when:**
  - [ ] When a card has ≥ 1 active hold, the status shall be `BLOCKED`, whatever `user_frozen` is.
  - [ ] When a card has no active hold and `user_frozen` is true, the status shall be `FROZEN`; otherwise `ACTIVE`.
  - [ ] When one of two active holds is lifted, the status shall stay `BLOCKED`.
  - [ ] When a lift of a fraud hold is requested, the hold shall stay active until approved.
  - [ ] If the approver is the requester or not a `compliance_officer`, approval shall fail.
  - [ ] If the actor is `fraud_system`, lift and lift request shall fail.
  - [ ] If a human-placed hold is lifted without a reason, the lift shall fail.
  - [ ] When a lift request is older than 24 h, approval shall fail as expired and the hold shall stay active; at exactly 24 h approval shall still succeed.
  - [ ] When the requester approves their own expired request, the error shall be the four-eyes violation (precedence).
  - [ ] When the requester withdraws, the hold shall return to active; a non-requester withdrawal shall fail.
  - [ ] Each function rejects every role it does not permit (tests parametrized over all roles, including `auditor`).
  - [ ] `expire_lift_request` reports whether it changed anything; naive datetimes are rejected.
  - [ ] 100 % branch coverage of `state.py`, enforced with `--cov-branch --cov-fail-under=100`.

### T-2 Money and limit validation
- **Prompt:** "Implement Decimal-to-minor-unit conversion and limit validation per Section 5, with property tests."
- **File:** `card_controls/domain/money.py`, `card_controls/domain/limits.py`, tests in `tests/unit/`
- **Function:** `parse_amount`, `to_minor_units`, `from_minor_units`, `validate_limits`
- **Details:** currency exponents from ISO 4217; reject, never round.
- **Serves:** MO-5 · EC-7, EC-9
- **Done when:**
  - [ ] If an amount has more decimals than the currency allows, it shall be rejected.
  - [ ] `"250.00" EUR` ↔ `25000` round-trips exactly (property test over random amounts).
  - [ ] Every invalid combination in EC-7 fails with an error naming each bad field.
  - [ ] All-null limits are valid (EC-9).
  - [ ] No `float` in either module.

### T-3 Prefixed IDs
- **Prompt:** "Implement prefixed ULID generation and parsing."
- **File:** `card_controls/domain/ids.py`, `tests/unit/test_ids.py`
- **Function:** `new_id(prefix)`, `parse_id(value, prefix)`
- **Details:** prefixes `card_`, `hold_`, `lreq_`, `aud_`.
- **Serves:** MO-4
- **Done when:**
  - [ ] Generated IDs carry the right prefix and sort by creation time.
  - [ ] Parsing an ID with the wrong prefix fails.

### T-4 Error model
- **Prompt:** "Create the RFC 9457 problem types from Section 5 and map domain errors to them."
- **File:** `card_controls/errors.py`, `tests/unit/test_errors.py`
- **Function:** problem classes, `to_problem(error, audience)`
- **Details:** the cardholder audience never gets reason, source or note.
- **Serves:** all MOs · INV-8
- **Done when:**
  - [ ] Each status in Section 5 has a problem type with a stable `type` URI.
  - [ ] Cardholder-audience problems contain no reason, source or note (INV-8).

### T-5 Database schema and migrations
- **Prompt:** "Create the initial Alembic migration and the PostgreSQL store for the data model in Section 5."
- **File:** `migrations/0001_initial.py`, `card_controls/stores/postgres.py`
- **Function:** migration `upgrade`/`downgrade`, repository functions per table
- **Details:** exactly the tables, columns, CHECKs and partial unique indexes of the Section 5 data model; `audit_log` writable only through an INSERT-only role.
- **Serves:** MO-1 to MO-5
- **Done when:**
  - [ ] All seven tables match the Section 5 data model (a schema test compares columns, types, CHECKs and indexes); no column can hold a PAN.
  - [ ] A second active fraud hold or a second pending lift request on the same hold is rejected by the database.
  - [ ] An UPDATE or DELETE on `audit_log` by the application role fails.
  - [ ] Migrations apply and roll back on an empty database.

### T-6 Audit writer with hash chain
- **Prompt:** "Implement the audit writer used inside every state-changing transaction, with a per-card hash chain and a verifier."
- **File:** `card_controls/services/audit.py`, `tests/integration/test_audit.py`
- **Function:** `record(tx, event)`, `verify_chain(card_id)`, `export_checkpoint(day)`
- **Details:** called by T-9 to T-13; rejected attempts recorded too (INV-5).
- **Serves:** MO-4 · INV-5
- **Done when:**
  - [ ] When a state change commits, exactly one audit record shall exist for it; on rollback none shall remain.
  - [ ] `verify_chain` detects an altered record, a deleted middle record and a deleted **last** record (head in `audit_heads` or the WORM checkpoint no longer matches).
  - [ ] When a domain check refuses a change (e.g. four-eyes), exactly one rejected-attempt record shall be committed and the refused change shall leave no trace.

### T-7 Idempotency store
- **Prompt:** "Implement Idempotency-Key storage and replay per Section 5."
- **File:** `card_controls/stores/idempotency.py`, `tests/integration/test_idempotency.py`
- **Function:** `begin(key, caller, request_hash)`, `complete(key, response)`
- **Serves:** MO-1, MO-2
- **Done when:**
  - [ ] Same key and body within 24 h → stored response, no second change.
  - [ ] Same key, different body → `422 idempotency-key-reuse`.
  - [ ] Two concurrent requests with the same key produce one change (race test).

### T-8 Read store and fail-closed reader
- **Prompt:** "Implement the Redis snapshot writer with compare-and-set by version, and the reader helper that authorization uses."
- **File:** `card_controls/stores/read_store.py`, `tests/integration/test_read_store.py`
- **Function:** `write_snapshot(card_id, snapshot)`, `read_decision_input(card_id)`
- **Details:** reader timeout 5 ms; any error → decline; writes and reads go to the Redis primary. Keys are generation-scoped (`ctl:{gen}:{card_id}`); one Lua script reads `ctl:active` and the snapshot atomically. While a rebuild is running (`ctl:building` set), every write goes to both the active and the building generation.
- **Serves:** MO-1, MO-6 · INV-2, INV-6, EC-8
- **Done when:**
  - [ ] When the stored version is ≥ the new version, the write shall be ignored.
  - [ ] When Redis is down, times out or the key is missing, the reader shall return `decline` (fault injection).
  - [ ] The snapshot contains no reason, note or PAN.
  - [ ] With a primary + replica setup, a read immediately after a write through the reader returns the new snapshot.
  - [ ] While `ctl:building` is set, a write lands in both generations (dual write).

### T-9 Place hold with write-through
- **Prompt:** "Implement placing a hold for ops and fraud callers with write-through and the enforcement-pending path."
- **File:** `card_controls/services/holds.py`, `tests/integration/test_place_hold.py`
- **Function:** `place_hold(actor, card_id, reason_code, note, idempotency_key)`
- **Serves:** MO-1, MO-2 · INV-1, INV-2, EC-3, EC-5, EC-12, EC-13, EC-20
- **Done when:**
  - [ ] When a hold is placed, the service shall commit (hold, audit, outbox, version), then write Redis, then return `201`.
  - [ ] If the Redis write fails after commit, the service shall return `503 enforcement-pending`, never `201`.
  - [ ] When a fraud signal repeats for a card with an active fraud hold, the existing hold shall be returned (`200`) and audited as `reconfirmed`.
  - [ ] Two concurrent holds on one card both succeed (EC-12).
  - [ ] After `201`, `read_decision_input` returns `decline`.
  - [ ] Given a `503` for key K, after the reconciler syncs, a retry with K returns `201` with the same hold id and creates no second hold or audit record (EC-3).
  - [ ] A new fraud signal cancels an open lift request (EC-21); a signal after a lift creates a new hold (EC-26).
  - [ ] Unknown `card_id` → `404`, no audit record, log line with `correlation_id` (EC-20).

### T-10 Lift a hold and four-eyes approval
- **Prompt:** "Implement lifting human-placed holds and the request/approve/reject flow for fraud holds."
- **File:** `card_controls/services/lift_requests.py`, `card_controls/services/holds.py`, `tests/integration/test_lift_hold.py`
- **Function:** `lift_hold`, `request_lift`, `approve_lift`, `reject_lift`, `withdraw_lift`
- **Serves:** MO-3 · INV-4, EC-2, EC-4, EC-17, EC-18, EC-19, EC-22, EC-25
- **Done when:**
  - [ ] When an ops user lifts a human-placed hold with a reason, it shall be lifted, audited and synced.
  - [ ] When a fraud-hold lift is requested, the card shall stay blocked until approval.
  - [ ] When a different `compliance_officer` approves with a `reason_code`, the hold shall be lifted; approval without a reason → `400`; self-approval → `403` (audited).
  - [ ] A second open request → `409`; approving an expired request → `409 lift-request-expired`, and the stored hold is still active afterwards.
  - [ ] Approve, reject or withdraw on a non-pending request → `409 lift-request-not-open` (EC-22); reject without a reason → `400`.
  - [ ] A new request after a rejection or withdrawal succeeds.
  - [ ] The fraud system calling lift or lift-request → `403` and one rejected-attempt audit record (EC-19).
  - [ ] Given a `503` for key K on lift or approve, after the reconciler syncs, a retry with K returns `200` with the lifted hold and creates no second change or audit record.
  - [ ] When one hold is lifted while another stays active, the card shall stay blocked.

### T-11 Lift-request expiry job
- **Prompt:** "Implement the scheduled job that expires lift requests older than 24 h."
- **File:** `card_controls/workers/lift_request_expiry.py`, `tests/integration/test_lift_request_expiry.py`
- **Function:** `expire_due_requests(now)`
- **Details:** runs every minute; idempotent; system actor `lift_request_expiry`.
- **Serves:** MO-3, MO-4 · EC-16, INV-5
- **Done when:**
  - [ ] When a request is older than 24 h, the job shall mark it `expired` and write one audit record `lift_request_expired`.
  - [ ] Running the job twice changes and audits nothing the second time.
  - [ ] The hold stays active; `lift_requests_expired_total` increments.

### T-12 Cardholder freeze, unfreeze and limits
- **Prompt:** "Implement cardholder freeze, unfreeze and limit updates with If-Match."
- **File:** `card_controls/services/cardholder_controls.py`, `tests/integration/test_cardholder_controls.py`
- **Function:** `freeze`, `unfreeze`, `set_limits`
- **Serves:** MO-5 · INV-2, INV-3, EC-1, EC-7, EC-11, EC-13, EC-23
- **Done when:**
  - [ ] Freeze, unfreeze and limit changes use write-through: success only once readable on the Redis primary, else `503 enforcement-pending`.
  - [ ] Freeze and unfreeze change `user_frozen`, are audited and synced; a no-op returns `200` without version bump or audit (EC-23).
  - [ ] Freeze and an ops hold run concurrently in both orders → status `BLOCKED`, `user_frozen` true, two audit records (EC-13).
  - [ ] Unfreeze with an active hold leaves the status `BLOCKED` with the neutral message (EC-1).
  - [ ] Stale `If-Match` on limits → `409 stale-version`; missing → `428`; invalid limits → `400`, old limits kept; rejected attempts audited. Freeze and unfreeze accept no `If-Match`.
  - [ ] Given a `503` for key K on freeze, unfreeze or limits, after the reconciler syncs, a retry with K returns `200` with the resulting state and creates no second change or audit record.

### T-13 Card status and holds views
- **Prompt:** "Implement the read endpoints that show a card's status and limits to its holder and to ops, and the ops list of a card's holds."
- **File:** `card_controls/services/cardholder_controls.py`, `card_controls/services/holds.py`, `tests/integration/test_card_view.py`
- **Function:** `get_controls(actor, card_id)`, `list_holds(actor, card_id)` (`GET /cards/{card_id}/holds`)
- **Details:** cardholder view: status, limits, version (for `If-Match`); ops views add holds with source, reason and lift-request history.
- **Serves:** MO-5 · INV-8, EC-9, EC-14
- **Done when:**
  - [ ] The cardholder sees status, limits (null = no limit) and version, but never reason, source or note.
  - [ ] Another customer's card → `404`, audited as `access_denied`.
  - [ ] `list_holds` returns active and lifted holds with their lift-request history to ops roles; a card without holds returns an empty list (EC-10); cardholder or fraud system → `403`.
  - [ ] p95 ≤ 300 ms under the T-20 load profile (NFR-4).

### T-14 Audit query endpoint
- **Prompt:** "Implement cursor-paginated reading of a card's audit trail for ops roles and auditors."
- **File:** `card_controls/services/audit.py`, `tests/integration/test_audit_query.py`
- **Function:** `list_audit(actor, card_id, cursor, limit)`
- **Details:** newest first; default 50, max 200; stable cursor on `audit_id`.
- **Serves:** MO-4 · NFR-6, EC-10
- **Done when:**
  - [ ] A card with no records returns `200` with an empty page (EC-10).
  - [ ] `limit` > 200 → `400`; paging through 10,000 records returns each record exactly once while new records are inserted.
  - [ ] A cardholder or the fraud system → `403`.

### T-15 API routers and role checks
- **Prompt:** "Expose the endpoints in Section 5 with role checks, idempotency and rate limits."
- **File:** `card_controls/main.py`, `card_controls/api/cardholder.py`, `card_controls/api/ops.py`, `card_controls/api/fraud.py`, `tests/integration/test_api_roles.py`
- **Function:** routers, dependencies for auth, idempotency and rate limiting
- **Serves:** MO-1, MO-2, MO-3, MO-5 · EC-14, EC-15, EC-19
- **Done when:**
  - [ ] A role-matrix test covers every endpoint × role; disallowed → `403` (or `404` for another customer's card).
  - [ ] Every POST or PUT without `Idempotency-Key` → `400`.
  - [ ] The 11th cardholder change within a minute → `429` with `Retry-After`, not audited (EC-15).

### T-16 Reconciler
- **Prompt:** "Implement the worker that re-syncs PostgreSQL to Redis and rebuilds Redis."
- **File:** `card_controls/workers/reconciler.py`, `tests/integration/test_reconciler.py`
- **Function:** `sync_pending()`, `rebuild_all()`
- **Serves:** MO-1, MO-6 · EC-3, EC-24, NFR-9
- **Done when:**
  - [ ] A pending hold is synced within 1 s; drift increments `reconciler_drift_total`.
  - [ ] A hold pending > 10 s raises an alert.
  - [ ] `rebuild_all` sets `ctl:building = g(n+1)`, copies every card from PostgreSQL into the new generation, then switches `ctl:active` with one `SET` and deletes the old generation afterwards; for 1 million cards it takes ≤ 5 min (perf fixture).
  - [ ] A change committed during the rebuild is present in the new generation after the switch (dual-write test).
  - [ ] During a rebuild, reads for unheld cards return allow and reads for held cards return decline (EC-24): no decline is caused by the rebuild itself.

### T-17 Outbox relay
- **Prompt:** "Implement the outbox relay that publishes committed changes."
- **File:** `card_controls/workers/outbox_relay.py`, `tests/integration/test_outbox.py`
- **Function:** `relay_batch()`
- **Serves:** MO-4
- **Done when:**
  - [ ] Each committed change produces one `card_controls.changed` event (at least once) with `correlation_id`.
  - [ ] The event schema is exactly the one in Section 5 (data model); a schema test fails if any other field appears.
  - [ ] Events contain no PAN, `reason_code`, `note`, actor identity or personal data.

### T-18 Telemetry, alerts and SLO dashboards
- **Prompt:** "Add the metrics, alerts and SLO dashboards listed in Section 9.2."
- **File:** `card_controls/telemetry.py`, `ops/dashboards/card_controls.json`, `tests/unit/test_telemetry.py`
- **Function:** metric definitions and alert rules
- **Serves:** MO-6 · EC-6, EC-8, NFR-6, NFR-8
- **Done when:**
  - [ ] Every metric in the Section 9.2 table exists with its threshold as an alert rule.
  - [ ] With N fixture cards, the fraud-burst alert fires at ⌈0.01·N⌉+1 fraud holds within 5 min and not at ⌈0.01·N⌉, and no hold is removed (EC-6).
  - [ ] A synthetic probe places and lifts a hold on a test card every minute and feeds the NFR-6 and NFR-8 dashboards.

### T-19 Sensitive-data guard
- **Prompt:** "Add tests that prove no sensitive data leaks into logs, responses or events."
- **File:** `tests/integration/test_no_sensitive_data.py`
- **Function:** log-capture and response-scan tests
- **Serves:** MO-4, MO-5 · INV-7, INV-8
- **Done when:**
  - [ ] Across the full API suite, no log line contains a hold note, a token or a Luhn-valid 13–19 digit number.
  - [ ] No cardholder response contains `reason`, `source` or `note`.

### T-20 Performance tests
- **Prompt:** "Write load tests for the targets in Section 4.2 and record the results."
- **File:** `tests/perf/test_latency.py`, `tests/perf/README.md`
- **Function:** load scenarios per NFR
- **Serves:** MO-1, MO-4, MO-5, MO-6 · NFR-1 to NFR-7
- **Done when:**
  - [ ] Hold acknowledgement → decline ≤ 2 s p99 over 1,000 holds (NFR-1).
  - [ ] Reader ≤ 5 ms p99 at 2,000 reads/s for 5 min, and holds at a 10,000/s burst (NFR-2, NFR-3).
  - [ ] Cardholder API p95 ≤ 300 ms, p99 ≤ 800 ms (NFR-4); hold placement p99 ≤ 1 s (NFR-5).
  - [ ] Audit page p95 ≤ 1 s for a card with 10,000 records (NFR-6).
  - [ ] Rate limits enforced at their thresholds (NFR-7).
  - [ ] Results recorded with environment details; numbers marked as assumed targets.

### T-21 Audit reconciliation job
- **Prompt:** "Implement the nightly job that compares state changes with audit records."
- **File:** `card_controls/workers/audit_reconciliation.py`, `tests/integration/test_audit_reconciliation.py`
- **Function:** `reconcile_audit(day)`
- **Details:** compares versions and state rows changed that day with audit records; also runs `verify_chain` per touched card.
- **Serves:** MO-4 · INV-5
- **Done when:**
  - [ ] On a consistent fixture database the job reports 0 mismatches.
  - [ ] One deleted or altered audit record is reported and `audit_reconciliation_mismatches` alerts.

## 11. Traceability matrix

| Objective | Tasks | Edge cases | Verified by |
|---|---|---|---|
| MO-1 | T-1, T-5, T-7, T-8, T-9, T-15, T-16, T-20 | EC-3, EC-12, EC-13, EC-20 | Integration + performance; shadow mode (authorization team) |
| MO-2 | T-1, T-7, T-9, T-15 | EC-5, EC-19, EC-20, EC-21, EC-26 | Integration + role matrix |
| MO-3 | T-1, T-10, T-11, T-15 | EC-2, EC-4, EC-16, EC-17, EC-18, EC-21, EC-22, EC-25 | Unit + integration; compliance sample review |
| MO-4 | T-3, T-5, T-6, T-11, T-14, T-17, T-19, T-20, T-21 | EC-10 | Integration; nightly reconciliation; quarterly review |
| MO-5 | T-1, T-2, T-12, T-13, T-15, T-19, T-20 | EC-1, EC-7, EC-9, EC-11, EC-13, EC-14, EC-15, EC-23 | Unit + integration + performance |
| MO-6 | T-8, T-16, T-18, T-20 | EC-6, EC-8, EC-24 | Fault injection, performance, SLO monitoring |

T-4 (error model) serves every objective. Every task T-1 to T-21 and every edge case EC-1 to EC-26 appears in this matrix.
