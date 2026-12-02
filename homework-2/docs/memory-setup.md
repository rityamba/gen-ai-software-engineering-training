# Memory setup

How project memory was installed and used for homework-2, and how to set it up again. The saved entries are in [memory-export.md](memory-export.md).

| | |
|---|---|
| **Plugin** | [claude-mem](https://github.com/thedotmack/claude-mem) for Claude Code |
| **Version** | 17.0.2 at the start (2026-11-29), 17.1.1 at the end (2026-12-01); it updated itself |
| **Scope** | user: one installation, one memory per repository |
| **Storage** | `~/.claude-mem/` on the developer's machine: a SQLite database and a search index. Cloud sync is off |
| **In this repository** | No database: it also holds every prompt, local paths and other projects. A selected export is committed instead |

## Install

You need Claude Code, Node.js 20.12 or newer, and Bun 1.1.31 or newer.

1. In Claude Code:

   ```
   /plugin marketplace add thedotmack/claude-mem
   /plugin install claude-mem
   ```

2. Restart Claude Code. The plugin's hooks and its local worker start by themselves.
3. Check in a terminal that it is active:

   ```bash
   claude plugin list
   ```

   `claude-mem@thedotmack` must be listed as enabled ([screenshot](screenshots/mem-plugin-active.png)).
4. Open chats from the repository root. claude-mem names a project after the folder, so a chat opened in another folder can create a second, empty project.

To take over the knowledge, paste [memory-export.md](memory-export.md) into a chat and ask: "Save each entry that is still current with `save_memory`, keep the titles." The new records get new IDs, so an ID inside a text (such as #152) points to the export and not to your database.

The database is also readable without the plugin. The export was made from this query, which only reads. Replace the project name if your clone has another folder name:

```bash
sqlite3 -readonly ~/.claude-mem/claude-mem.db \
  "SELECT id, title, narrative, created_at FROM observations
   WHERE project = 'gen-ai-software-engineering-training'
     AND subtitle = 'Manual memory' AND title LIKE 'HW2%' ORDER BY id;"
```

## What goes where

| Place | Holds | Example |
|---|---|---|
| Repository: plans and code | The truth about the product | Priority rules, API contracts |
| claude-mem, automatic entries | What happened: read, changed, found | "Branch review cycle 2 clears with no blocking findings" |
| claude-mem, `save_memory` | Decisions with reasons, pitfalls with fixes | [#90](memory-export.md#entry-90): why FastAPI |
| claude-mem, work state | Where the work is and what is open | Phase 5 done, what Phase 6 takes over |
| Claude Code's own `MEMORY.md` | How to work with the author; stays on the machine | "Chat in Ukrainian, documents in English" |

Mostly what the code does not show was saved on purpose; some entries repeat a decision from the plans together with its pitfall. There are 13 such entries ([screenshot](screenshots/memory-entries.png)): the stack and its reason, how to run and test, request and import pitfalls, classification, web UI, testing and documentation lessons, and corrections. The ticket model and the endpoint map were left out on purpose: they are in the plans, and a copy would only go out of date.

## How it was used in each phase

The [`/phase` skill](../../.claude/skills/phase/SKILL.md) makes memory a fixed part of the work:

1. **Recall, before any code.** Search for `HW2` and the topic of the phase, look at the context, open only the two or three useful entries (`search`, `timeline`, `get_observations`). Then compare them with the plans and the code; the repository wins.
2. **Save, before the commit.** Propose one or two entries, look for duplicates, show the text, save only after a "yes". A replacement says `Supersedes: ...`.

Rules: titles start with `HW2`, because memory is shared by all homeworks; no secrets, personal data or local paths.

## Recall in later sessions

**1. Continue without pasting the project (2026-11-29, a new session before Phase 1).** The prompt, translated from Ukrainian:

> We continue homework-2. Do not read files. What is the stack, what are the decisions and why, and which step are we on? You may search in claude-mem. Give a source for each statement: entry ID, work state, session summary or MEMORY.md.

From the answer (shortened and translated):

> - Backend: Python + FastAPI, front-end: React + Vite (#90). Why FastAPI: to practise a new stack after Node/Express in homework-1; do not propose going back to Express (#90). Why React: no separate reason was given (#90).
> - D15: PUT must contain category, priority and status; otherwise a forgotten status would reopen a resolved ticket (#61, #66).
> - Do not mount StaticFiles at `/`: it breaks 404 and 405 (#80, #84, #96).
> - Phase 0 is closed, next is Phase 1 (work state).
> - Out of date: #55 was replaced by #61; #29 describes a deleted plan (#60). Not found: the rejected alternatives of D20 and D21, cut off in #61.

The same session then ran `/phase 1`.

**2. Which plans do we follow?** A new session answered from memory, with IDs, and did not rely on the outdated #29: [screenshot](screenshots/memory-recall-new-session.png). It ran no search: it used the titles and summaries loaded at the start, one of which already called #29 outdated, and took the exact file paths from the git status.

**3. Contradicting entries (2026-11-30).** A new session was asked how a broken upload is answered. It found #152 and its correction #239 and trusted the newer, measured one: [screenshot](screenshots/memory-stale-entry.png).

## Experiments

| # | Question | Result |
|---|---|---|
| E1 | Does search prefer an entry saved on purpose? | No. [#90](memory-export.md#entry-90) got no priority over automatic entries; a precise title helps |
| E2 | Does `<private>` keep text out of memory? | Yes for claude-mem: the marker was in no table, log or search index, and still was not two days and many session summaries later. It stays in Claude Code's own transcript, so it is no place for secrets |
| E3 | Can a new session continue from memory alone? | Yes, see recall 1. The reason for the stack came only from the entry saved on purpose |
| E4 | How should a search be worded? | With the mechanism and an ID. Of three queries, "what about the errors?" (in Ukrainian) found almost nothing, "HW2 error contract 422" gave background, "HW2 multipart field file BR-004" found the task carried over. None had #152 in its first five results |
| E5 | Which of two contradicting entries wins? | The correction, and the contradiction was named. But #239 corrects only #152: automatic entries #136 and #155 kept the old claim until [#773](memory-export.md#entry-773) corrected them in Phase 7. No prediction was written down before this run |
| E6 | Does an answer from memory agree with the code? | Yes where the code could show it: the single-file rule and its message were confirmed. What the framework answers to each broken body still rests on the recorded probes |

E1 to E5 are not laboratory tests. A new session is not empty: claude-mem loads titles and the last summaries at the start, and in E5 a summary already hinted at the answer. A planned E7 (memory before writing tests) was not run as a separate experiment; recall in step 0 of `/phase 5` did that job.

## What to watch out for

- **Automatic entries make mistakes.** One invented a reason for D16 (#66), one kept cut-off output (#61). Several entries from the same source do not confirm each other.
- **Memory goes out of date and does not delete.** An old plan stayed next to the new one. Save a correction that names every entry it replaces.
- **Answers in dialogs are not recorded** (`AskUserQuestion` is skipped by default), so decisions made there must be saved on purpose.
- **Search can miss.** Phase 1 did not find #152 with a query on its own subject. Read the titles loaded at the start too.
- **Prompts are stored as typed.** Before a commit, check the export for paths, emails and keys.
- **It costs quota.** A background agent writes the automatic entries.
