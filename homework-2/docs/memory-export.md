# Memory export

The entries about homework-2 that were saved on purpose in claude-mem, in the order they were saved. How memory was set up and used: [memory-setup.md](memory-setup.md).

- **Selection:** every entry saved with `save_memory` and titled `HW2 ...`. The several hundred entries that claude-mem wrote by itself are not exported: they repeat the repository, contain mistakes and hold local paths.
- **Text:** copied unchanged from the database. Dates are UTC. Numbers such as #90 are claude-mem record IDs; a number without an entry here is an automatic one.
- **Where memory and the repository disagree, the repository is right.**

| ID | Title | Phase | Saved | Status |
|---|---|---|---|---|
| #90 | [HW2 why FastAPI + React: practising a new stack](#entry-90) | 0 | 2026-11-29 | Current |
| #96 | [HW2 how to run and test: pitfalls](#entry-96) | 0 | 2026-11-29 | Current |
| #104 | [HW2 M1/M2 in #99 are memory entry names, not milestones](#entry-104) | 0 | 2026-11-29 | Corrects #99 |
| #152 | [HW2 FastAPI request pitfalls and fixes](#entry-152) | 1 | 2026-11-29 | One claim corrected by #239 |
| #153 | [HW2 review lesson: full coverage hid a slow check](#entry-153) | 1 | 2026-11-29 | Current |
| #238 | [HW2 import pitfalls: size and XML namespaces](#entry-238) | 2 | 2026-11-30 | Current |
| #239 | [HW2 multipart failures: correction to #152](#entry-239) | 2 | 2026-11-30 | Corrects #152 |
| #291 | [HW2 classification rules and pitfalls](#entry-291) | 3 | 2026-11-30 | Import time replaced by #507 |
| #437 | [HW2 web UI rules and pitfalls](#entry-437) | 4 | 2026-11-30 | Current; supersedes #343 |
| #507 | [HW2 concurrency tests and performance baselines](#entry-507) | 5 | 2026-11-30 | Current; supersedes the import time in #291, #295 and #433 |
| #682 | [HW2 documentation: model choice and verification pitfalls](#entry-682) | 6 | 2026-12-01 | Current |
| #773 | [HW2 multipart failures: correction to #136 and #155](#entry-773) | 7 | 2026-12-01 | Corrects #136 and #155 |
| #774 | [HW2 memory evidence: export and verification pitfalls](#entry-774) | 7 | 2026-12-01 | Current |

<a id="entry-90"></a>

## #90 HW2 why FastAPI + React: practising a new stack

*Saved 2026-11-29 15:07 UTC, phase 0. Current.*

> HW2 stack: Python + FastAPI backend, React + Vite front-end. Reason for the backend (user's own, 2026-11-29): to practise a new stack, because homework-1 was built on Node.js/Express. So reusing homework-1 code was knowingly given up; do not propose going back to Express to save effort. No separate reason was given for React. Details live in homework-2/docs/technical-implementation-plan.md (AD-1, AD-2).

<a id="entry-96"></a>

## #96 HW2 how to run and test: pitfalls

*Saved 2026-11-29 15:08 UTC, phase 0. Current.*

> Commands: homework-2/docs/technical-implementation-plan.md, section 1; run them from homework-2/. caplog adds its own handler, so a green caplog test does not prove logs are visible: check in a separate process. Never mount StaticFiles at "/": it breaks 404/405. httpx kept although Starlette recommends httpx2: the user decided to postpone (2026-11-29).

<a id="entry-104"></a>

## #104 HW2 M1/M2 in #99 are memory entry names, not milestones

*Saved 2026-11-29 15:20 UTC, phase 0. Corrects #99.*

> Corrects #99. M1 and M2 there are names of memory entries: #90 (why FastAPI + React) and #96 (run and test pitfalls). Milestones M1–M4 are a different thing, defined in homework-2/docs/product-execution-plan.md, section 7.1. Review timing, confirmed by the user on 2026-11-29: branch-reviewer runs inside /phase 1, after the phase code is written and before its commit.

<a id="entry-152"></a>

## #152 HW2 FastAPI request pitfalls and fixes

*Saved 2026-11-29 15:54 UTC, phase 1. One claim corrected by #239.*

> FastAPI answers unparsable bodies (deep nesting, huge numbers, non-UTF-8) with its own 400 text; errors.py maps that text to the contract, so check the mapping after a FastAPI upgrade. The same text can appear for multipart failures: Phase 2 must report field `file`, not "Malformed JSON" (BR-004). Starlette's 405 Allow names only the first matching route; errors.py recomputes it. redirect_slashes=False is deliberate: /tickets/ must be 404.

<a id="entry-153"></a>

## #153 HW2 review lesson: full coverage hid a slow check

*Saved 2026-11-29 15:54 UTC, phase 1. Current.*

> Phase 1 had 100% coverage, yet the repeated-filter check was quadratic: 10,000 query keys took 1.65 s and blocked the event loop (async dependency). Found by branch-reviewer reading the code, then measured. In async code, check cost on long input, not only correctness.

<a id="entry-238"></a>

## #238 HW2 import pitfalls: size and XML namespaces

*Saved 2026-11-30 09:29 UTC, phase 2. Current.*

> Limits on parts do not limit their product: 10,000 records (D32) plus 50 tags and 100 fields (D35) still allowed a 65 MB report and 942 MB of memory, so D36 caps total problems at 100,000. An XML namespace URI is copied into every element name: a 110 KB file took 809 MB; reject it in TreeBuilder.start_ns, because iterparse events come only after a whole chunk. Coverage was 100% each time; measure memory on hostile input. Found by review cycle 2 after cycle 1 missed it.

<a id="entry-239"></a>

## #239 HW2 multipart failures: correction to #152

*Saved 2026-11-30 09:29 UTC, phase 2. Corrects #152.*

> Corrects one claim in "HW2 FastAPI request pitfalls and fixes"; the rest of it still holds. Probed: broken multipart does not give "Malformed JSON". Starlette answers 400 with its own text ("Missing boundary in multipart.") and no details. FastAPI's file parameter also silently keeps one of several files and accepts an empty file name. Hence get_upload reads the form itself and reports field `file`.

<a id="entry-291"></a>

## #291 HW2 classification rules and pitfalls

*Saved 2026-11-30 16:29 UTC, phase 3. Import time replaced by #507.*

> HW2 Phase 3 decisions and pitfalls (confirmed 2026-11-30). D37: creation and import reject unknown, repeated or invalid query parameters; ignoring a typo in auto_classify would import everything unclassified, and importing again creates duplicates (D16). D38: a hyphen ends a keyword, so "security-related" matches; accepted cost: "non-critical" counts as "critical". Pitfall: TicketService.classify must call classify() inside store.update (under the lock), otherwise a simultaneous PUT can leave a classification of replaced text. 15 mutations were all caught, yet sequential tests could not see this one; the review found it (BR-001) and test_a_simultaneous_update_waits_until_the_classification_is_stored now fails when the call leaves the lock. Measured once: a 5 MB import with auto_classify takes about 2 s; the performance threshold belongs to Phase 5 (BR-003).

<a id="entry-437"></a>

## #437 HW2 web UI rules and pitfalls

*Saved 2026-11-30 18:30 UTC, phase 4. Current; supersedes #343.*

> HW2 Phase 4 decisions (confirmed 2026-11-30): D39 one tag per line, because tags may contain commas; D40 lists in steps of 100; D41 ask before discarding a form. Pitfalls: (1) only a 4xx proves a write did not happen; after 5xx, an unreadable 2xx or no answer, the UI must say it may have been completed, or a repeated import creates duplicates (D16). (2) Client validation must never be stricter than the server: trim White_Space, count code points, no type="email" (browsers rewrite IDN domains), accept ideographic dots. (3) A React form needs a new key per visit, or "Discard" keeps its values. (4) jsdom with 100% line coverage missed an error notice off-screen; only a real browser showed it. Supersedes: UI email validator rejects ideographic-dot domains the server accepts (#343; fixed as BR-003 and BR-004 in commit 530d4d1).

<a id="entry-507"></a>

## #507 HW2 concurrency tests and performance baselines

*Saved 2026-11-30 19:05 UTC, phase 5. Current; supersedes the import time in #291, #295 and #433.*

> HW2 Phase 5 (2026-11-30). 100% coverage did not show that tests catch defects: mutations did. Survivors: an import stored ticket by ticket (readers finished before the import wrote) and overwritten client categories (sample data agrees with the rules). Fixes: delays inside the store and classifier, readers that poll until the import ends, checking every snapshot, "not vacuous" assertions, data that contradicts the rules. Run concurrency tests about 10 times: one version failed in about half of the runs on correct code. A frozen clock adds 1 µs per update, so the sum reveals lost updates. Largest import (10,000 records, almost 5 MB, auto_classify): median 3.9 s with coverage, 3.4 s without, on an Apple M2 Max. Supersedes: the "about 2 s for 5 MB" figure in HW2 classification rules and pitfalls (#291), also in #295 and #433.

<a id="entry-682"></a>

## #682 HW2 documentation: model choice and verification pitfalls

*Saved 2026-12-01 10:38 UTC, phase 6. Current.*

> - Copilot CLI 1.0.114: every explicitly named model tried was unavailable; only `--model auto` worked and chose mai-code-2-flash. The usage flag is `--usage-output-file`.
> - Authors may claim checks they did not do: Copilot invented examples it said came from the running app. Run every example against a server.
> - `LOG_LEVEL` does not hide classification decisions.
> - Check that the port is free AND stop if it is not: live checks once went to a demo that was already running and left extra tickets.
> - Checklists must work in sequence, not only step by step: Postman and the manual API checks leave tickets behind, so the 100/6 counts need a fresh `demo/run.sh`.
> - A critic without the code (Grok 4.5) found unclear text well but guessed about the code; check each finding before use.

<a id="entry-773"></a>

## #773 HW2 multipart failures: correction to #136 and #155

*Saved 2026-12-01 15:35 UTC, phase 7. Corrects #136 and #155.*

> Corrects one claim in #136 (BR-004) and #155: broken multipart does not give "Malformed JSON". See #239 for what was measured and how get_upload handles it. The requirement to report field `file` still holds. Lesson: a correction retires only the entries it names, so search for every entry with the same claim before saving it.

<a id="entry-774"></a>

## #774 HW2 memory evidence: export and verification pitfalls

*Saved 2026-12-01 15:35 UTC, phase 7. Current.*

> Select manual entries by subtitle "Manual memory", not only by the HW2 title: automatic entry #244 has that prefix too. Open each screenshot and claim only what it shows: one linked as "continued the work" itself said that no search was run. Do not type a privacy marker into the checking command: the check is recorded too (E2 found the marker's prefix in tool_uses).
