# Homework 4: 4-Agent Pipeline

**Author:** Marharyta Ilinova

One command runs a chain of AI agents that checks bug research, fixes the code, reviews its security and writes unit tests. The agents work on a small notes API that started with two bugs and an SQL injection.

```bash
./run-pipeline.sh
```

Setup and all commands are in [HOWTORUN.md](HOWTORUN.md).

## Result

| Problem | Before | After |
|---|---|---|
| `GET /notes?page=1&limit=2` | `Note 3`, `Note 4` | `Note 1`, `Note 2` |
| `PUT /notes/999` | 200 | 404 |
| Search for `%' OR 1=1 --` | shows the private note | shows nothing |

- The pipeline passed in about 2.5 minutes and cost about $0.66 ([log](docs/pipeline-run.txt)).
- The agents added 16 tests. All 31 tests pass.
- 12 of the 16 new tests fail on the original code, so they do detect the bugs. The other 4 cover edge cases that already worked.

## Pipeline

```mermaid
flowchart LR
  R["Bug Researcher"] --> V["Research Verifier"]
  V --> P["Bug Planner"]
  P --> F["Bug Fixer"]
  F --> S["Security Verifier"]
  S --> T["Unit Test Generator"]
```

| Agent | Model | Why this model | Result |
|---|---|---|---|
| [Bug Researcher](agents/bug-researcher.agent.md)* | Sonnet 5.5 | Searching a small codebase is a routine task, and the next agent checks it | [research](context/bugs/001/research/codebase-research.md) |
| [Research Verifier](agents/research-verifier.agent.md) | Opus 5.5 | A missed research error leads to a wrong fix | [verified research](context/bugs/001/research/verified-research.md) |
| [Bug Planner](agents/bug-planner.agent.md)* | Sonnet 5.5 | The causes are already verified and the fixes are small | [plan](context/bugs/001/implementation-plan.md) |
| [Bug Fixer](agents/bug-fixer.agent.md) | Sonnet 5.5 | Follows an exact plan | [fix summary](context/bugs/001/fix-summary.md) |
| [Security Verifier](agents/security-verifier.agent.md) | Opus 5.5 | Finding vulnerabilities needs the strongest reasoning | [security report](context/bugs/001/security-report.md) |
| [Unit Test Generator](agents/unit-test-generator.agent.md) | Sonnet 5.5 | Writes tests by clear rules, and the test run checks them | [test report](context/bugs/001/test-report.md) |

\* Helper agents. The other four are the required ones.

Two skills are added to the agents automatically: [research quality](skills/research-quality-measurement.md) for the Research Verifier and [FIRST](skills/unit-tests-FIRST.md) for the Unit Test Generator.

## Approach

- **Limits are enforced, not requested.** Each agent can write only to its own files. The Security Verifier cannot edit code, and the Bug Fixer cannot edit tests.
- **The script does not trust the word "done".** After each step it checks the report, its status and which files changed. At the end it runs all tests itself, and then runs the new tests on the original code, where at least one must fail.
- **The reviewing agents were tested too.** The Research Verifier found a wrong line number planted in the research. The Security Verifier found the SQL injection in the unfixed code, although the fix summary claimed it was fixed. See [agent checks](docs/agent-checks/README.md).

The full design is in [pipeline-design.md](docs/pipeline-design.md).

## Remaining security findings

The [security report](context/bugs/001/security-report.md) has no critical or high findings. It lists three smaller ones that were not seeded and are outside the scope of this bug report, so they were left unfixed:

- **Medium:** the app does not check the `Host` header, which could allow a DNS rebinding attack.
- **Low:** updating a private note without `is_private` makes it public.
- **Info:** `%` and `_` act as wildcards in search.

## Project structure

| Path | Content |
|---|---|
| `agents/`, `skills/` | Agent instructions and skills |
| `run-pipeline.sh`, `pipeline.py` | The single command and the script behind it |
| `context/bugs/001/` | Bug report and all agent reports |
| `src/` | Notes API (Python, Flask, SQLite) |
| `tests/` | Original tests, with the agent's tests in `tests/generated/` |
| `demo.sh` | Shows the three problems or their fixes |
| `docs/` | Design, agent checks, run log and screenshots |

## AI tools

Claude Code was used to design and write the app, the agents, the pipeline script and the documentation. The agents themselves also run on Claude Code. The fixes in `src/`, the tests in `tests/generated/` and the reports in `context/bugs/001/` were produced by the pipeline and not edited by hand.
