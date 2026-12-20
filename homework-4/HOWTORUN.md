# How to Run

Run all commands from the `homework-4/` folder.

## Requirements

- macOS or Linux with `bash`, `curl` and `git`
- [uv](https://docs.astral.sh/uv/). It installs Python and the dependencies on the first run.
- [Claude Code](https://claude.com/claude-code), signed in. Needed only for the pipeline. Tested with version 2.1.352.

## App

Start the app at `http://127.0.0.1:5050`:

```bash
uv run python src/app.py
```

Try it from another terminal:

```bash
curl -H 'Content-Type: application/json' -d '{"title": "Groceries", "body": "Milk"}' http://127.0.0.1:5050/notes
curl 'http://127.0.0.1:5050/notes?page=1&limit=10'
curl 'http://127.0.0.1:5050/notes/search?q=Gro'
```

Notes are stored in `notes.db`. To use another port or file, set `PORT` or `NOTES_DB`.

## Tests and demo

```bash
uv run pytest -q   # expected: 31 passed
./demo.sh          # compares expected and actual results for the three problems
```

The demo uses a temporary database.

## Pipeline

The repository contains the result of the pipeline, so the bugs are already fixed. Do not skip step 1: the pipeline deletes the old reports when it starts, and on fixed code it has nothing to fix.

To run the pipeline again:

1. Restore the code with the bugs and remove the generated tests:

   ```bash
   git checkout 9b55da4 -- src
   rm -rf tests/generated
   ./demo.sh   # shows the bugs again
   ```

   `9b55da4` is the commit with the original code. If git cannot find it, the clone is shallow: run `git fetch --unshallow` first.

2. Run all agents:

   ```bash
   ./run-pipeline.sh
   ```

   This takes about 3 minutes and uses your Claude plan or API credit (about $0.66 in the recorded run). Old reports in `context/bugs/001/` are replaced.

3. Check the result with `./demo.sh` and `git diff HEAD`.

To go back to the committed version, discarding the new run:

```bash
rm -rf tests/generated
git checkout HEAD -- src tests context
```

To debug one agent, for example the Security Verifier:

```bash
./run-pipeline.sh --only security-verifier
```

## If something fails

| Message | What to do |
|---|---|
| `Claude Code CLI is not installed` | Install Claude Code, then run `claude` once and sign in |
| `Port 5051 is already in use` | `PORT=5052 ./demo.sh` |
| `bug-researcher reported FAIL` | The bugs are probably already fixed. Restore the code as in step 1 |
| `reported PASS but changed nothing in` | The agent did not do its work. Restore the code as in step 1 and run the pipeline again |
| `every new test also passes on the original code` | The new tests do not detect the bugs. Restore the code as in step 1 and run the pipeline again |
| `changed files it must not change` | Do not edit project files while the pipeline is running |
