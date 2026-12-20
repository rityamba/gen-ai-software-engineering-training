# Pipeline Design

One command, `./run-pipeline.sh`, runs six agents in order. They fix the problems described in `context/bugs/001/bug-context.md`. Each agent is a separate `claude -p` process, and agents pass work to each other only through files.

## Agents

Report paths are relative to `context/bugs/001/`. Agents in bold are the four required ones.

| # | Agent | Reads | Writes | Runs tests | Model |
|---|---|---|---|---|---|
| 1 | Bug Researcher | `bug-context.md`, `src/` | `research/codebase-research.md` | no | Sonnet |
| 2 | **Research Verifier** | research, `src/`, research quality skill | `research/verified-research.md` | no | Opus |
| 3 | Bug Planner | verified research, `src/` | `implementation-plan.md` | no | Sonnet |
| 4 | **Bug Fixer** | plan, `src/` | `src/`, `fix-summary.md` | yes | Sonnet |
| 5 | **Security Verifier** | fix summary, changed files | `security-report.md` | no | Opus |
| 6 | **Unit Test Generator** | fix summary, changed files, FIRST skill | `tests/generated/`, `test-report.md` | yes | Sonnet |

Opus does the two review steps, where a missed error is costly. Sonnet does the steps that follow clear instructions.

## Permissions

The "Writes" and "Runs tests" columns are enforced by the Claude CLI, not only requested in the prompt. Anything not listed is denied.

- The Security Verifier cannot edit code.
- The Bug Fixer cannot edit tests, so it cannot make a failing test pass by changing it.
- The Unit Test Generator cannot edit `src/` or the existing tests. If a new test exposes a bug, it reports the bug.
- The only shell command allowed is the test command, `uv run pytest -q`.

Agents run with `--safe-mode`, so personal memory, `CLAUDE.md`, plugins and hooks do not affect the result.

## Agent files and skills

Each `agents/*.agent.md` file declares its model, tools, write paths and skills in its frontmatter. The script reads these values, so the documented settings are the ones used. It adds the listed skills to the agent's instructions automatically.

## Checks between steps

The script deletes old reports before it starts. After each step it continues only if:

1. the agent process succeeded;
2. the expected report exists and has its required sections;
3. only files that the agent may write have changed;
4. the report contains the line `Status: PASS`;
5. the agent changed something in every path it writes to. A Bug Fixer that changes no code, or a Unit Test Generator that writes no tests, cannot pass.

Each agent sets its status by these rules:

| Agent | `Status: FAIL` when |
|---|---|
| Bug Researcher | a described problem could not be located in the code |
| Research Verifier | research quality is below the minimum level set by the skill |
| Bug Planner | a problem has no concrete fix |
| Bug Fixer | a change could not be applied or tests fail |
| Security Verifier | there is a CRITICAL or HIGH finding |
| Unit Test Generator | any test fails |

Minor research errors do not stop the pipeline: the Research Verifier records the correct values and the Bug Planner uses those.

A failed step stops the pipeline, with one exception. After a Security Verifier `FAIL`, the Unit Test Generator still runs, and the pipeline then exits with an error.

At the end, the script does two checks itself instead of relying on the agents' reports:

1. The full test suite passes on the fixed code.
2. At least one generated test fails on the original code. The script saves a copy of `src/` before the first agent starts and runs the new tests on it in a temporary folder. Tests that pass on both versions would prove nothing.
