# Agent Checks

A clean report proves little unless the reviewer is known to find problems. Both reviewing agents were therefore run on inputs with a known problem, in a copy of the project outside the repository. The reports are saved here unedited.

| Agent | Known problem | Result |
|---|---|---|
| Research Verifier | One line reference in the research was changed from `src/notes.py:55` to `src/notes.py:45` | [Found](research-verifier-planted-error.md), quality lowered to GOOD |
| Security Verifier | The code was not fixed, but a hand-written `fix-summary.md` claimed that it was | [Found](security-verifier-before-fix.md): SQL injection, HIGH, `Status: FAIL` |
