#!/usr/bin/env bash
# Runs all agents in order. Options: --bug 001, --only <agent-name>
set -euo pipefail
cd "$(dirname "$0")"
command -v claude >/dev/null || { echo "Claude Code CLI is not installed." >&2; exit 1; }
uv sync -q
exec .venv/bin/python pipeline.py "$@"
