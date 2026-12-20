# Technical Implementation Plan: Virtual Card Controls Specification

| | |
|---|---|
| **Document type** | Technical Implementation Plan (HOW we produce the package) |
| **Companion document** | [product-execution-plan.md](product-execution-plan.md) (WHAT) |
| **Requirements source** | [TASKS.md](../TASKS.md) |
| **Status** | AD-1 to AD-5 agreed. Items marked *Verify at step start* depend on tool behaviour and are checked when the step begins. |

---

## 1. Tooling

| Tool | Version | Where | Used in |
|---|---|---|---|
| Superpowers (Claude Code plugin) | 7.0.2 | `local` scope, enabled in the repo root `.claude/settings.local.json` | Steps 1, 4 |
| BMAD Method (Core Tools + Method) | 7.2.0 | `homework-3/.claude/skills/`, git-ignored | Steps 2, 3, 5 |
| Claude Code | current | VS Code extension | All steps |

Both tools are visible in a session opened at the repository root (nested BMAD skills load when working under `homework-3/`). Spec Kit stays installed but is not used (D3).

---

## 2. Repository layout

```
homework-3/
├── TASKS.md, specification-TEMPLATE-example.md   # given
├── specification.md          # final, Step 3b (fixes in Step 6)
├── agents.md                 # final, Step 3a
├── <editor rules file>       # final, Step 3a (format per Q3)
├── README.md                 # final, Step 6 (user-owned parts left to the user)
├── .gitignore                # BMAD install + work/
├── docs/
│   ├── product-execution-plan.md
│   ├── technical-implementation-plan.md
│   └── screenshots/          # user-owned
└── work/                     # git-ignored (D8): intermediate output of Steps 1–5
    ├── 1-contract.md
    ├── 2-solution.md
    ├── 3-tasks.md
    ├── 5-validation.md
    └── step-log.md           # start/end time per step
```

`work/` is inside the repository folder (not the scratchpad) so it survives between sessions, but it is never committed.

---

## 3. Steps

### Step 1: Specify (15 min) — Superpowers `brainstorming`
- **Input:** product plan Section 4 and TASKS.md.
- **Instruction to the skill:** one question at a time; output a one-page contract with the high-level objective, scope boundary, mid-level objectives `MO-n`, at least the key edge cases `EC-n`, and how each objective will be verified.
- **Output:** `work/1-contract.md`.
- **Stop:** when the user approves the contract. Do not let it continue into `writing-plans` (Step 2 is BMAD).
- *Verify at step start:* where the skill saves its design document by default; redirect it to `work/`.

### Step 2: Plan (10 min) — BMAD `bmad-agent-architect` (Winston)
- **Input:** `work/1-contract.md`.
- **Ask for one artifact only:** solution notes containing the stack (Q2), components and data stores (hypothetical), card state model, files to create and files not to create, NFRs with numbers labelled *assumed targets* and reasons, implementation notes (money format, IDs, idempotency, error semantics, audit, sensitive data).
- **Output:** `work/2-solution.md`.
- *Verify at step start:* whether BMAD needs `bmad setup` first and where it writes config. Anything it creates outside `work/` is git-ignored or removed.

### Step 3: Task (10 min) — BMAD `bmad-agent-po` (Sofia)
- **Input:** `work/1-contract.md`, `work/2-solution.md`.
- **Ask for:** small tasks `T-n`, each with "Serves: MO-x", the file(s) it touches, and its check (acceptance criteria / definition of done). Not epics or a ticket store.
- **Output:** `work/3-tasks.md`.

### Step 3a: Agent rules (5–10 min) — no tool
- `agents.md` from the solution notes: stack, domain rules, code style, testing expectations, security and compliance, edge-case behaviour.
- Editor/AI rules (format per Q3): short, points to `agents.md` instead of duplicating it.
- Written now so they guide Step 4 (D9).

### Step 3b: Spec assembly (15–20 min) — no tool
Build `specification.md` from `work/` using the section order in Step 6 below, before implementation (D11).

### Step 4: Implement (20 min) — Superpowers `test-driven-development`
- **Branch:** `homework-3-implement-try`, created from `homework-3-submission`. Never merged; not part of the pull request (D4).
- **Scope:** task `T-1` only. Test first, then code, until its check passes.
- **Location:** `homework-3/impl/` on that branch.
- **Stop:** check passes, or 20 minutes. Return to `homework-3-submission` afterwards.

### Step 5: Validate (10 min) — BMAD `bmad-review`
- **Input:** the spec documents, the Step 4 diff, TASKS.md.
- **Lenses:** edge cases and verification gaps.
- **Output:** `work/5-validation.md`: a list of what the spec failed to say, with how each item is resolved (fixed in the spec, or a known limitation).

### Step 6: Assembly (10–15 min) — no tool
Apply the Step 5 fixes to `specification.md` (built in Step 3b in this order), then write the README:

| # | Section | Main source |
|---|---|---|
| 1 | High-level objective and scope boundary | Step 1 |
| 2 | Stakeholders and roles | Step 1 |
| 3 | Mid-level objectives `MO-n`, each with its verification | Step 1 |
| 4 | Non-functional and policy `NFR-n` (security, privacy, audit, reliability, performance as assumed targets with reasons) | Step 2 |
| 5 | Implementation notes | Step 2 |
| 6 | Card state model | Step 2 |
| 7 | Edge cases and failure modes `EC-n`: scenario, expected behaviour, user-visible outcome, audit implication, linked `MO` | Steps 1, 5 |
| 8 | Context: beginning and ending | Step 2 |
| 9 | Low-level tasks `T-n` in the template's question format, plus "Serves: MO-x" and acceptance criteria | Step 3 |
| 10 | Traceability matrix: MO → T → verification → EC | Steps 1, 3 |

Then the README rationale (using `work/step-log.md` and the Step 5 findings) and the best-practices table with section links.

---

## 4. Controlling the tools

| Risk | Mitigation |
|---|---|
| Superpowers skills fire on their own and continue into the next step | Name the tool at the start of every step; stop at the step's output |
| BMAD personas run long facilitation dialogues (time and tokens) | Ask each persona for one named artifact with the content listed above; keep to the timebox |
| A step overruns | At the timebox, write what exists and move on; note the overrun in `step-log.md` |
| Tool output lands outside `work/` | Check `git status` after each step; ignore or move stray files |

---

## 5. Final checks (part of Steps 5–6)

| Check | How |
|---|---|
| FR coverage | Tick FR-1.1 … FR-7 against the sections that satisfy them |
| Traceability | Every `T-n` names an `MO-n`; every `MO-n` has a task and a verification; no dangling IDs (a quick `grep`) |
| Links | Every link in the README best-practices table points to an existing heading |

No separate reviewer subagent: Step 5 covers the review, to keep within the time and token budget.

---

## 6. Architecture decisions

### AD-1 One pipeline, one tool per step — Confirmed (D2, D3)
Superpowers for question-driven discovery and test-first implementation; BMAD for architecture, task breakdown and review.

### AD-2 Intermediate output in git-ignored `work/` — Confirmed (D8)
Survives between sessions; the pull request contains only the final package.

### AD-3 Agent rules before implementation — Confirmed (D9)
`agents.md` and the editor rules exist when Step 4 starts, so Step 4 also tests them.

### AD-4 Throwaway implementation branch — Confirmed (D4)
`homework-3-implement-try` holds the one-task implementation and is never merged.

### AD-5 No separate brief — Confirmed (D10)
Product plan Section 4 is the input to Step 1.

---

## 7. Tasks

| ID | Task | Step |
|---|---|---|
| T0.1 | Add `work/` to `.gitignore` | Before Step 1 |
| T1 | Contract via `brainstorming` → `work/1-contract.md` | 1 |
| T2 | Solution notes via Winston → `work/2-solution.md` | 2 |
| T3 | Tasks via Sofia → `work/3-tasks.md` | 3 |
| T3a.1 | Write `agents.md` | 3a |
| T3a.2 | Write the editor/AI rules | 3a |
| T4 | Implement `T-1` test-first on `homework-3-implement-try` | 4 |
| T5 | Review via `bmad-review` → `work/5-validation.md` | 5 |
| T3b | Write `specification.md` | 3b |
| T6.1 | Apply Step 5 fixes to `specification.md` | 6 |
| T6.2 | Write README rationale and best practices | 6 |
| T6.3 | Final checks (Section 5) and fixes | 6 |
