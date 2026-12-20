# Homework 3: Specification-Driven Design — Virtual Card Controls

**Student:** Marharyta Ilinova
**Date:** 2026-12-05

## Task summary
A specification package for a regulated finance feature: **controls for already issued virtual cards**. The bank's ops/compliance staff and its automated fraud system can place a *hold* that stops a risky card within seconds. The cardholder cannot override a hold. A fraud hold is lifted only with four-eyes approval. Cardholders can freeze their own card and set spending limits, and every change is provable through a tamper-evident audit trail.

| File | What it is |
|---|---|
| [specification.md](specification.md) | The layered specification: objectives, NFRs, implementation notes, state model, 26 edge cases, verification, context, 21 low-level tasks, traceability matrix |
| [agents.md](agents.md) | How an AI coding agent must behave while implementing the spec |
| [CLAUDE.md](CLAUDE.md) | Editor/AI rules for Claude Code: short *Always / Never / FinTech-safe defaults* list pointing to `agents.md` |
| [docs/product-execution-plan.md](docs/product-execution-plan.md), [docs/technical-implementation-plan.md](docs/technical-implementation-plan.md) | How the package was produced (decisions D1–D13) |

No implementation is part of the submission.

---

## Rationale

### Why this feature and this primary goal
Virtual card *controls* are narrower than the full card lifecycle, but they still carry the hard parts of a regulated system: a state machine with competing actors, money values, permission boundaries, audit evidence and a latency-critical read path. The user (as product owner) set one primary goal at the start: **"let ops/compliance stop a risky card fast"**. That goal ranks every later trade-off: safety beats convenience (fail closed, holds win over cardholder actions), and cardholder self-service is secondary.

### How the specification was produced
The work followed the class's spec-driven loop with timeboxes, using two AI toolkits, one per step:

| Step | Tool | Output |
|---|---|---|
| Specify | Superpowers `brainstorming` | One-page contract: objective, mid-level objectives, key edge cases, approach chosen from three |
| Plan | BMAD Winston (architect), `solution-design` template | Components, data, state model, NFR numbers, implementation notes, files to create and **not** to create |
| Task | BMAD Sofia (product owner), EARS acceptance criteria | Ordered task checklist with objective links |
| Agent rules | — | `agents.md`, `CLAUDE.md` (written *before* implementation so they could steer it) |
| Implement | Superpowers `test-driven-development` | Task T-1 built test-first on a throwaway branch, as a check that the spec is executable |
| Validate | BMAD `bmad-review` (edge-case and verification-gap lenses) | List of what the spec failed to say |

Two external reviews were also applied. The first found structural gaps against TASKS.md: a missing Context layer, uncovered NFRs and missing edge-case categories. The second checked that the validation fixes had landed.

### What the implement-and-validate loop changed
Implementing T-1 surfaced 5 gaps; the two review lenses found 24 more: **29 in total**. 23 became spec fixes, 6 were product decisions taken by the owner, and 2 affected only the throwaway tests. Several were contradictions between rules that a plain read-through does not show:
- **Rejected attempts vs rollback:** "audit every rejected attempt in the same transaction" would have been erased by the rollback of the refused change. Now checks run before writes and the rejection is audited in its own transaction (INV-5).
- **Idempotency vs partial failure:** a retry after `503 enforcement-pending` would have replayed the stored 503 forever. Now 503 is not stored as final (Section 5).
- **Replica reads:** "acknowledged" did not mean "enforced" if authorization read a Redis replica. Now reads and writes go to the primary (INV-2).
- **Write-through only for holds:** a cardholder could have been told "frozen" while payments still passed. Write-through now covers every change that affects authorization.
- **Rebuild vs fail closed:** a 5-minute Redis rebuild would have declined all payments for longer than the whole monthly 99.99 % budget. Now the rebuild uses a new keyspace that is swapped in atomically (NFR-9).

The spike also showed that a *measurable* done-check works: the "100 % branch coverage" criterion exposed the one guard written before its test, and the guard was deleted and redone test-first.

### How the performance targets were chosen
All numbers are labelled **assumed targets** and each has a one-line reason next to it ([Section 4.2](specification.md#42-performance-and-reliability-assumed-targets)). They come from the primary goal, not from generic "fast" wording:
- **2 s from hold acknowledgement to the first declined payment** (NFR-1): card-testing attacks fire many attempts per second, so seconds cap the loss. The write-through design makes this provable: "acknowledged" means "readable by authorization".
- **5 ms Redis / 15 ms end-to-end control check** (NFR-2): the card network gives the issuer a few hundred milliseconds for the whole authorization, so the control check gets a small slice.
- **Interactive and ops latencies, rate limits, pagination, availability** (NFR-3 to NFR-8) follow from who waits: a cardholder on a phone, an ops agent mid-investigation, an auditor paging evidence. The read path gets 99.99 % because fail closed turns its outages into declined payments.

### How deep verification goes, and why
Verification depth follows risk. Every objective names its test categories **and** a human or operational checkpoint ([Section 8.1](specification.md#81-per-objective)). Every task ends with EARS-style "Done when" lines that an implementer can tick off. Pure domain rules get 100 % branch coverage because they encode the invariants. Integration tests use real PostgreSQL and Redis because the riskiest failures live between the two stores. Some targets cannot be proven by a test suite (30-day availability), and the spec says so explicitly: they are verified by SLO monitoring ([Section 8.2](specification.md#82-requirements-verified-by-monitoring-not-tests)). The traceability matrix links every objective to its tasks, edge cases and verification ([Section 11](specification.md#11-traceability-matrix)).

### Known limitations
- All numbers are assumed targets for a mid-size issuer and need real traffic data.
- Shadow mode and spend counting belong to the authorization team; the spec lists them as dependencies, not tasks.
- `agents.md` and `CLAUDE.md` were tested only by the same AI session that wrote them, which is not an independent check. A fresh agent session would be a stronger test.

---

## Industry best practices and where they appear

| Practice | Where |
|---|---|
| Fail closed on unreadable risk state | [INV-6](specification.md#41-invariants), [EC-8](specification.md#7-edge-cases-and-failure-modes), [agents.md §3](agents.md#3-domain-rules-never-break-these) |
| Four-eyes (maker-checker) for releasing fraud holds; segregation of duties | [MO-3, roles](specification.md#2-stakeholders-and-roles), [INV-4](specification.md#41-invariants), [state model](specification.md#6-card-and-hold-state-model), EC-4/EC-25 |
| No tipping-off: the cardholder never learns why the bank blocked the card (AML practice) | [INV-8](specification.md#41-invariants), EC-1, [CLAUDE.md](CLAUDE.md) |
| Append-only, tamper-evident audit trail (hash chain), long retention, reconciliation | [Section 4.3](specification.md#43-security-privacy-and-audit-policy), T-6, T-21 |
| PCI DSS scope reduction: no PAN, CVV or expiry anywhere, including test data | [INV-7](specification.md#41-invariants), [agents.md §4](agents.md#4-data-handling-and-security), T-19 |
| Data classification and log hygiene for restricted fields | [Section 4.3](specification.md#43-security-privacy-and-audit-policy), [agents.md §4](agents.md#4-data-handling-and-security) |
| Idempotency keys for every write; deduplication of repeated fraud signals | [Section 5](specification.md#5-implementation-notes), [agents.md §6](agents.md#6-writes-errors-concurrency), T-7 |
| Money as decimal strings in the API and integer minor units in storage; reject, never round; no floats | [Section 5](specification.md#5-implementation-notes), [agents.md §5](agents.md#5-money-ids-time), T-2 |
| Optimistic concurrency (`If-Match`) and row locking | [Section 5](specification.md#5-implementation-notes), EC-11, EC-12 |
| Standard error format (RFC 9457) and enumeration protection (`404` for other customers' cards) | [Section 5](specification.md#5-implementation-notes), EC-14, T-4 |
| Transactional outbox for events | [Section 5](specification.md#5-implementation-notes), T-17 |
| SLOs with error-budget alerts; measurable latency budgets | [Section 4.2](specification.md#42-performance-and-reliability-assumed-targets), [metrics table](specification.md#92-ending-context), T-18 |
| Safe rollout: feature flag and shadow mode before enforcement | [Section 8.1](specification.md#81-per-objective), [Section 9](specification.md#9-context) |
| Least privilege per identity (customer JWT, staff roles, mTLS service, read-only reader) | [Section 2](specification.md#2-stakeholders-and-roles), T-15 |
| Test-first development and real dependencies in integration tests | [agents.md §8](agents.md#8-testing-and-verification), [CLAUDE.md](CLAUDE.md) |
| Edge cases as a first-class table with user-visible outcome and audit implication | [Section 7](specification.md#7-edge-cases-and-failure-modes), [agents.md §9](agents.md#9-how-to-treat-edge-cases) |
