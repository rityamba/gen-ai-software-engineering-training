"""Runs the agents one by one and checks the result of each step.

See docs/pipeline-design.md. Start it with ./run-pipeline.sh.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEST_COMMAND = "uv run pytest -q"
AGENT_TIMEOUT_SECONDS = 900
IGNORED = {".git", ".venv", ".pytest_cache", "__pycache__", "tmp"}

STEPS = [
    "bug-researcher",
    "research-verifier",
    "bug-planner",
    "bug-fixer",
    "security-verifier",
    "unit-test-generator",
]
# A failed security review does not stop the test generator.
CONTINUE_AFTER_FAIL = {"security-verifier"}


class StepError(Exception):
    pass


def load_agent(name, bug_dir):
    """Read an agent file: settings from the frontmatter, the rest is the prompt."""
    text = (ROOT / "agents" / f"{name}.agent.md").read_text()
    _, header, prompt = text.replace("{bug}", bug_dir).split("---\n", 2)
    agent = dict(line.split(": ", 1) for line in header.strip().splitlines())
    for key in ("tools", "skills", "writes", "sections"):
        agent[key] = [item.strip() for item in agent.get(key, "").split(",") if item.strip()]
    for skill in agent["skills"]:
        prompt += f"\n\n<skill>\n{(ROOT / 'skills' / f'{skill}.md').read_text()}</skill>\n"
    agent["prompt"] = prompt
    return agent


def build_command(agent):
    allowed = ["Read", "Grep", "Glob"]
    allowed += [f"Edit(/{path})" for path in agent["writes"]]
    if "Bash" in agent["tools"]:
        allowed.append(f"Bash({TEST_COMMAND})")
    return [
        "claude", "--print", "Do your task now. Reply with one short sentence when done.",
        "--append-system-prompt", agent["prompt"],
        "--model", agent["model"],
        "--tools", ",".join(agent["tools"]),
        "--allowedTools", ",".join(allowed),
        "--permission-mode", "dontAsk",
        "--safe-mode",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--output-format", "json",
    ]  # fmt: skip


def snapshot():
    """Map each project file to a hash of its content."""
    return {
        path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in ROOT.rglob("*")
        if path.is_file() and not IGNORED & set(path.relative_to(ROOT).parts)
    }


def run_agent(agent):
    try:
        process = subprocess.run(
            build_command(agent),
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=AGENT_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise StepError(f"no result after {AGENT_TIMEOUT_SECONDS} seconds") from None
    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError:
        result = {}
    if process.returncode != 0 or not result or result.get("is_error"):
        raise StepError(f"agent failed: {result.get('result') or process.stderr.strip()}")
    return result


def check_step(agent, before, after):
    """Check the files themselves instead of trusting the agent's answer."""
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    forbidden = [path for path in changed if not any(fnmatch(path, rule) for rule in agent["writes"])]
    if forbidden:
        raise StepError(f"changed files it must not change: {', '.join(forbidden)}")

    report = ROOT / agent["report"]
    if agent["report"] not in changed or not report.is_file():
        raise StepError(f"did not write {agent['report']}")
    text = report.read_text()
    missing = [name for name in agent["sections"] if not re.search(rf"^## {re.escape(name)}\s*$", text, re.M)]
    if missing:
        raise StepError(f"report has no section: {', '.join(missing)}")
    status = re.findall(r"^Status: (PASS|FAIL)\s*$", text, re.M)
    if len(status) != 1:
        raise StepError("report must have exactly one line 'Status: PASS' or 'Status: FAIL'")
    return changed, status[0]


def run_step(name, bug_dir):
    agent = load_agent(name, bug_dir)
    (ROOT / agent["report"]).unlink(missing_ok=True)
    print(f"\n=== {name} ({agent['model']})", flush=True)
    if agent["skills"]:
        print(f"    skills:  {', '.join(agent['skills'])}", flush=True)

    before = snapshot()
    result = run_agent(agent)
    changed, status = check_step(agent, before, snapshot())

    for path in changed:
        print(f"    changed: {path}")
    denied = [item.get("tool_name", "?") for item in result.get("permission_denials", [])]
    if denied:
        print(f"    denied:  {', '.join(denied)}")
    seconds = result.get("duration_ms", 0) / 1000
    print(f"    {status} in {seconds:.0f}s, ${result.get('total_cost_usd', 0):.2f}", flush=True)
    return status


def main():
    parser = argparse.ArgumentParser(description="Run the bug-fixing agents in order.")
    parser.add_argument("--bug", default="001", help="folder name in context/bugs/ (default: 001)")
    parser.add_argument("--only", choices=STEPS, help="run a single agent, for debugging")
    args = parser.parse_args()

    bug_dir = f"context/bugs/{args.bug}"
    if not re.fullmatch(r"[\w-]+", args.bug) or not (ROOT / bug_dir / "bug-context.md").is_file():
        parser.error(f"{bug_dir}/bug-context.md not found")

    steps = [args.only] if args.only else STEPS
    for name in steps:  # old reports must not look like new results
        (ROOT / load_agent(name, bug_dir)["report"]).unlink(missing_ok=True)

    failed = []
    for name in steps:
        try:
            status = run_step(name, bug_dir)
        except StepError as error:
            print(f"    ERROR: {error}")
            return 1
        if status == "FAIL":
            failed.append(name)
            if name not in CONTINUE_AFTER_FAIL:
                print(f"\nPipeline stopped: {name} reported FAIL.")
                return 1

    if args.only:
        return 1 if failed else 0

    print(f"\n=== Final check: {TEST_COMMAND}", flush=True)
    if subprocess.run(TEST_COMMAND.split(), cwd=ROOT).returncode != 0:
        failed.append("final tests")

    if failed:
        print(f"\nPipeline FAILED: {', '.join(failed)}")
        return 1
    print("\nPipeline PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
