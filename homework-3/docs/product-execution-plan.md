# Product & Execution Plan: Virtual Card Controls Specification

| | |
|---|---|
| **Document type** | Product & Execution Plan (WHAT we deliver and in WHAT order) |
| **Companion document** | [technical-implementation-plan.md](technical-implementation-plan.md) (HOW) |
| **Requirements source** | [TASKS.md](../TASKS.md) |
| **Status** | Approach agreed (D1–D11). Feature scope settled in Step 1 and Step 2; the authoritative version is [specification.md](../specification.md). |

---

## 1. How to read this document

1. **TASKS.md wins.** If this plan and TASKS.md disagree, TASKS.md applies.
2. **The deliverable is documents.** The one-task implementation in Step 4 is a check of the spec, not a deliverable (D4).
3. **Feature details are decided during the steps**, by the user answering the tools' questions. This plan fixes only the boundaries.

| Label | Meaning |
|---|---|
| **[Req]** | Stated in TASKS.md |
| **[Decided]** | Agreed with the user; see the [Decision log](#81-decision-log) |
| **[Proposal]** | Pending the user's confirmation |
| **[Open]** | Undecided; see [Open questions](#82-open-questions) |

---

## 2. Overview and goals

The homework asks for a **specification package** for a small finance feature in a regulated environment [Req]. We produce it by following the class's spec-driven loop with fixed timeboxes, using **Superpowers** and **BMAD Method** together (D2, D3).

| # | Goal | Source |
|---|---|---|
| G1 | A layered `specification.md` that a team or an AI agent can execute without guessing | [Req] |
| G2 | Every low-level task traces to a mid-level objective; every objective has a verification method | [Req] |
| G3 | Edge cases, verification and performance targets are first-class parts of the spec | [Req] |
| G4 | `agents.md` and one set of editor/AI rules that make an AI partner behave consistently in FinTech | [Req] |
| G5 | A `README.md` with the rationale and best practices mapped to spec sections | [Req] |
| G6 | Fit the class timeboxes and a low token budget | [Decided, D2] |

---

## 3. Scope boundaries

**In scope:** the four deliverables in `homework-3/` [Req]; implementing the first task once, to test the spec (D4).

**Out of scope:** a full implementation, API or UI [Req]; committing intermediate tool output (D8); Spec Kit (D3); submission items owned by the user (screenshots, README header, AI-usage write-up, the pull request).

---

## 4. Feature scope: virtual card controls [Decided, D1, D12]

The bank can **stop a risky virtual card fast and provably**. Ops/compliance staff **and the automated fraud system** place *holds* that the cardholder cannot override. A fraud hold is lifted only after a second person, a `compliance_officer`, approves (four-eyes). Cardholders can freeze their card and set limits. Every change is audited.

| Stakeholder | Interest |
|---|---|
| End-user (cardholder) [Req] | Control their own card; never sees why the bank blocked it |
| Ops / compliance [Req] | Stop risky cards within seconds; lift holds with a reason; prove who did what |
| Fraud system [Decided, D12] | Place holds automatically; never lift them |
| Payment authorization (system) | Reads card state and limits; keeps spend totals |

**Outside the feature:** card issuance and KYC, PAN display or tokenization, the transaction list, spend counting, card replacement, disputes, notifications, card closure.

The detailed objectives, edge cases and tasks are in [specification.md](../specification.md); this section only records the boundary.

---

## 5. Requirements for the final package [Req]

| # | Requirement |
|---|---|
| FR-1.1 | **High-level objective**: one outcome statement plus a one-sentence scope boundary |
| FR-1.2 | **Mid-level objectives**: several observable, testable objectives, each with an ID |
| FR-1.3 | **Non-functional & policy**: security, privacy, audit/logging, reliability, performance budgets as numbers or ranges |
| FR-1.4 | **Implementation notes**: data handling, idempotency, error semantics, money and ID formats, rules an agent must not break |
| FR-1.5 | **Context**: specific beginning and ending context (hypothetical systems allowed) |
| FR-1.6 | **Low-level tasks**: many small tasks, each linked to the objective(s) it serves |
| FR-1.7 | Goes beyond `specification-TEMPLATE-example.md` |
| FR-2 | **Edge cases** table scoped to the feature (empty states, partial failures, concurrency, invalid limits, stale data, permission boundaries, fraud-like patterns), with user-visible outcome **and** audit implication for important flows |
| FR-3 | **Verification** per mid-level objective; several tasks end with acceptance criteria / definition of done |
| FR-4 | **Performance**: measurable targets; hypothetical numbers labelled *assumed targets*, with a FinTech reason |
| FR-5 | **`agents.md`**: stack assumptions, domain rules, code style, testing expectations, security and compliance, edge-case behaviour |
| FR-6 | **Editor/AI rules**: one rule set (naming, patterns, what to avoid, FinTech-safe defaults) |
| FR-7 | **`README.md`**: student and task summary (header by the user); rationale incl. how performance targets and verification depth were chosen; best practices with links to the sections where they appear |

---

## 6. Steps and timeboxes [Decided, D2]

| Step | Time | Tool | Output | Done when |
|---|---|---|---|---|
| 1. Specify | 15 min | Superpowers `brainstorming` | One-page contract: objective, mid-level objectives, edge cases, how we will know | The user approved the contract |
| 2. Plan | 10 min | BMAD Winston (architect) | Solution notes: files to create and not to create, NFRs and performance numbers, implementation notes, stack | Stack decided (Q2); numbers labelled as assumed targets |
| 3. Task | 10 min | BMAD Sofia (product owner) | Small tasks, each with its own check and the objective it serves | Every task has a check and an objective |
| 3a. Agent rules | 5–10 min | — | `agents.md` and the editor/AI rules | Written before Step 4 (D9) |
| 3b. Spec assembly | 15–20 min | — | `specification.md` in the TASKS.md layer format | FR-1 to FR-4 met; built before Step 4 (D11) |
| 4. Implement | 20 min | Superpowers `test-driven-development` | First task only, test first, in a separate branch | Its check passes, or the timebox ends |
| 5. Validate | 10 min | BMAD `bmad-review` | List of what the spec failed to say, compared with the diff and TASKS.md | Each gap is fixed in the spec or recorded as a known limitation |
| 6. Assembly | 10–15 min | — | Step 5 fixes applied to `specification.md`; README rationale and best practices | FR-1 to FR-7 are met |

Total: about 85–95 minutes.

---

## 7. Main flow

1. Each step starts by saying which tool runs it, and stops at its output or its timebox.
2. When a tool tries to continue into the next step on its own (for example, Superpowers moving from brainstorming to `writing-plans`), it is stopped and the next step's tool takes over.
3. The user answers the tools' questions as the product owner. Decisions go into the step's output.
4. Start and end times of each step are recorded, for the README rationale.

---

## 8. Decisions and open questions

### 8.1 Decision log
| # | Decision | Date |
|---|---|---|
| D1 | Feature: controls for an already issued virtual card (freeze/unfreeze, limits, ops/compliance view). Mid-sized. | 2026-12-05 |
| D2 | Follow the class loop with timeboxes (Specify 15 / Plan 10 / Task 10 / Implement 20 / Validate 10) plus agent rules and assembly; keep token use low. Replaces the earlier plan of three separate toolkit runs. | 2026-12-05 |
| D3 | Tools: Superpowers and BMAD combined, one tool per step (Section 6). Spec Kit is not used; the user already uses it at work. | 2026-12-05 |
| D4 | Step 4 implements the first task only, in a separate branch that is not part of the pull request. | 2026-12-05 |
| D5 | Two plan documents (product and technical), as in earlier homeworks. | 2026-12-05 |
| D6 | BMAD is installed in `homework-3/` and git-ignored. | 2026-12-05 |
| D7 | Superpowers is installed with `local` scope (this repository only, not committed). | 2026-12-05 |
| D8 | Intermediate tool output is not committed; the reviewer sees only the final package. | 2026-12-05 |
| D9 | `agents.md` and the editor rules are written before Step 4, so they guide the implementing agent. | 2026-12-05 |
| D10 | No separate brief: Section 4 of this plan is the input to Step 1. | 2026-12-05 |
| D11 | `specification.md` is assembled before Step 4 (not in Step 6), so the implementation tests the real spec and the links from `agents.md` and `CLAUDE.md` resolve. Prompted by an external review. | 2026-12-05 |
| D12 | Holds come from ops users and the fraud system; fraud holds need four-eyes (`compliance_officer` ≠ requester) to lift; fail closed; authorization keeps spend totals (Steps 1–2). | 2026-12-05 |
| D13 | Editor/AI rules format: `homework-3/CLAUDE.md`. | 2026-12-05 |

### 8.2 Open questions
None. Q1 (no extra stakeholders beyond the fraud system), Q2 (Python + FastAPI) and Q3 (`CLAUDE.md`) are resolved.
