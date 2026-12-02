---
name: phase
description: Runs one implementation phase of the current homework end to end - recall project memory, implement the phase from the plans, get an independent review from the branch-reviewer subagent (at most 2 review cycles), fix the findings, update the Postman collection, propose memory entries, and stop before committing. Invoke as `/phase <number>`, for example `/phase 3`.
---

# Phase workflow

`$ARGUMENTS` is the phase number. If it is empty or not a number, look at `git log --oneline` for the last `Phase N` commit, propose `N + 1`, and ask the user to confirm before doing anything else.

Talk to the user in Ukrainian. Code, docs, test names and commit messages stay in English.

`<hw>` below is the homework directory: take it from the branch name (`homework-2-submission` → `homework-2`); ask if the branch does not name one. The product plan (what) is `<hw>/docs/product-execution-plan.md` and the technical plan (how) is `<hw>/docs/technical-implementation-plan.md`. The technical plan's "Stack and commands" section defines the install, test, lint and format commands and the Postman paths. Use those commands wherever a step says "run the checks".

Keep the user posted with one short line at the start of each step ("Крок 2/6: рев'ю, цикл 1").

## Learning moments

The user does this homework to practise skills. At the important moments below, pause with a short block that starts with **«🎓 Зверніть увагу»**: what is happening, why it matters, what to look at or try. Skip trivial steps.

- **Recall:** what loaded by itself, what had to be searched for, which source an answer came from.
- **Save:** why this fact belongs in memory and a neighbouring one does not.
- **Memory failure:** an entry is wrong, outdated or duplicated.
- **Experiment** (if the user's plan has one for this phase): ask for their prediction first, let them do the action, then compare.
- **Context-Model-Prompt:** why this context, model and prompt fit the step.
- **AI mistake:** a review or test found a problem; how it became visible.
- **Important decision:** the options and the cost of each.

## Step 0 — Preconditions

- Run `git status --porcelain`. If there are uncommitted changes under `<hw>/` that belong to an earlier phase, stop and ask whether to commit them first. Mixing phases in one commit breaks the "each phase is committed" Definition of Done.
- **Recall memory.** Search claude-mem for the homework's prefix (`HW2` for `homework-2`) plus the phase topic: `search` → `timeline` → `get_observations` for only the two or three useful IDs. Show the user the IDs and what they say, then check them against the plans and the code. Memory is a hint; the repository wins. Report any entry that is wrong or outdated.
- Read the phase in the product plan (objective, acceptance criteria, the FR and D items it covers), its tasks `T<N>.*` in the technical plan with the contracts and AD-x decisions they cite, and the matching tasks in `<hw>/TASKS.md`.
- If an item the phase depends on is still marked Proposal or Proposed, ask the user to confirm it before coding, then update its label.
- If the plans leave a behaviour open that the implementation must decide, ask now with AskUserQuestion rather than guessing.

## Step 1 — Implement

- Implement every task of the phase, following the existing code conventions (layering routes → validators/services → store, shared constants, error contract, test names that state the behaviour).
- Add unit and integration tests for every acceptance criterion, a valid and an invalid case per rule.
- Update earlier tests only when the new behaviour legitimately changes them, with a one-line comment why; never weaken an assertion just to make it pass.
- Run the checks in `<hw>/`. All must pass before Step 2.
- Screenshot reminder (one line): suggest screenshotting the green test run, with a filename like `docs/screenshots/phase-<N>-tests.png`.

## Step 2 — Independent review (cycle 1)

Spawn the `branch-reviewer` subagent with the Agent tool. Give it only:

- `homework: <hw>`, `phase: <N>`, `cycle: 1`, `language: Ukrainian`
- `report_path`: `<session scratchpad directory>/phase-<N>-review-cycle-1.md` (absolute path; never inside the repository)

**Time limit: 10 minutes for both cycles together** (7 + 3). Start a background `caffeinate -i sleep 420` (cycle 2: `sleep 180`) with the Bash tool in the same response as the agent; it also keeps the machine awake. If the timer ends first, stop the agent with TaskStop, use the findings already in the report, and tell the user what was not reviewed. If the agent fails on a server error, retry once within the remaining time, otherwise ask the user.

Do not pass your own reasoning or a summary of what you think is wrong: the value of this review is that it is not anchored on the implementation.

## Step 3 — Fix

Read the report file. Then:

- **`Needs decision` findings:** ask the user with AskUserQuestion, one question per finding, options taken from the report's Open questions table. Record each answer; if it changes a documented contract, update the relevant line in the plans as part of the fix.
- **Other Critical/High/Medium/Low findings:** fix them in severity order, following the report's "Instructions for the fixing agent" block (smallest change, satisfy the acceptance criteria, add the named tests).
- **Informational:** do not act; mention them in the final summary.
- A finding about the Postman collection is handled in Step 5, not here.
- Re-run tests, lint and format check.

**Cycle 2** runs only if at least one finding was fixed in this step. Spawn `branch-reviewer` again with `cycle: 2`, `report_path: <scratchpad>/phase-<N>-review-cycle-2.md`, `previous_report_path` set to the cycle-1 report, and the list of IDs you fixed or skipped (with one-line reasons). Then:

- fix any regression or unconfirmed fix it reports, re-run the checks;
- **do not start a third review cycle.** Anything still open after cycle 2 goes into the final summary for the user to decide.

## Step 4 — Collection prerequisites

Decide whether the phase added or changed HTTP behaviour (new endpoint, new query parameters, new status codes or fields, changed error messages). If it did not, skip Step 5 and say so.

## Step 5 — Update the Postman collection

Use the collection (Postman v2.1 JSON) and environment paths from the technical plan. Create them if this is the first phase with HTTP behaviour to cover.

- Make the edit with a small Node script in the scratchpad that parses, changes and re-serialises the file, and keep the existing style: 2-space indent, non-ASCII characters escaped as `\uXXXX`, trailing newline. For an existing file, first check that a parse/serialise round-trip of the untouched file is byte-identical, so the diff contains only your change.
- Update folder descriptions that the phase made stale.
- Add requests for the new behaviour, success and error cases, each with `pm.test` assertions in the style of the existing ones. Assert shapes and contracts, not totals that grow when the collection is run repeatedly against the same server.
- Place new folders in a sensible run order (before "Unknown routes").
- Verify: start the server with the technical plan's run command on spare port 3999 in the background, run `postman collection run <collection> -e <environment> --env-var baseUrl=http://localhost:3999` **twice in a row**, require 0 failed assertions in both runs, then stop the server. The collection must not depend on sample data being loaded or absent. If `demo/run.sh` exists, also run the collection twice against a server started with `PORT=3999 demo/run.sh` (seeded), then stop it by its PID; never stop servers with `pkill`.
- Screenshot reminder (one line): suggest screenshotting the collection run.

## Step 6 — Memory, then stop before commit

Propose one or two durable memory entries for claude-mem: decisions with their reasons, or pitfalls with their fixes, that the code alone does not show. Search for duplicates first. Title them with the homework prefix (`HW2 import rules and parser pitfalls`); an entry that replaces an older one says `Supersedes: <title>`. Include no secrets, personal data or local absolute paths. Show the text and save it with `save_memory` only after the user says yes.

Report to the user, briefly:

- what the phase implemented (by acceptance criterion);
- review: findings per cycle, what was fixed, what was decided and how, what is left open;
- test count, coverage, lint, and the Postman run result;
- paths of the review reports (full absolute paths);
- a proposed commit message in the repo's style, e.g. `feat(<hw>): Phase <N> <short title>`.

Then wait. Commit only after the user explicitly says yes. Never push or open a PR from this workflow.

## Never

- Write review reports into the repository (they belong in the scratchpad).
- Add screenshots, README header fields, AI-usage notes or PR text to the plan documents: those are the user's.
- Run more than two review cycles.
