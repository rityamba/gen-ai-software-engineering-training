#!/usr/bin/env bash
# Builds the UI, starts the API and the UI on one address, waits until GET /health answers
# and loads the 100 sample tickets (FR-10.2, UF-6). The server keeps running in the
# foreground; press Ctrl+C to stop it. All data is in memory and lost when it stops.
#
# Usage: demo/run.sh [--no-seed]
#   --no-seed   start with an empty store
# Environment: PORT (default 8000), LOG_LEVEL (default INFO)
set -euo pipefail

usage() {
  sed -n '6,8p' "$0" | sed 's/^# \{0,1\}//'
}

seed=1
for arg in "$@"; do
  case "$arg" in
    --no-seed) seed=0 ;;
    -h | --help) usage; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; usage >&2; exit 2 ;;
  esac
done

cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required: https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "Node.js with npm is required to build the UI: https://nodejs.org" >&2
  exit 1
fi

port="${PORT:-8000}"
if ! [[ "$port" =~ ^[1-9][0-9]{0,4}$ ]] || [ "$port" -gt 65535 ]; then
  echo "PORT must be a number from 1 to 65535." >&2
  exit 2
fi
# Not "localhost": it can also be the IPv6 address, where something else may listen.
base_url="http://127.0.0.1:${port}"

echo "Installing the Python dependencies..."
uv sync --locked --quiet

# npm writes this file at the end of an installation.
if ! [ frontend/node_modules/.package-lock.json -nt frontend/package-lock.json ]; then
  echo "Installing the UI dependencies..."
  npm --prefix frontend ci --no-audit --no-fund
fi
echo "Building the UI..."
npm --prefix frontend run build --silent

health_ok() {
  .venv/bin/python demo/seed.py --check "$base_url" 2>/dev/null
}

# Another instance answering on this port would get the sample tickets instead of ours.
if health_ok; then
  echo "Port ${port} is already in use. Stop that service or set PORT." >&2
  exit 1
fi

.venv/bin/python -m uvicorn ticket_system.app:create_app --factory \
  --host 127.0.0.1 --port "$port" &
server_pid=$!
stop() {
  kill "$server_pid" 2>/dev/null || true
  # The port is free again when this script ends.
  wait "$server_pid" 2>/dev/null || true
}
trap stop EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

healthy=0
deadline=$((SECONDS + 10))
while [ "$SECONDS" -lt "$deadline" ]; do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    echo "The server exited before it became healthy (is port ${port} already in use?)." >&2
    exit 1
  fi
  if health_ok; then
    healthy=1
    break
  fi
  sleep 0.2
done
if [ "$healthy" -ne 1 ]; then
  echo "GET ${base_url}/health did not answer within 10 seconds." >&2
  exit 1
fi

if [ "$seed" -eq 1 ]; then
  .venv/bin/python demo/seed.py "$base_url"
else
  echo "Skipping the sample tickets (--no-seed)."
fi

echo "Open ${base_url}/ for the UI. Try demo/sample-requests.http. Press Ctrl+C to stop."
wait "$server_pid"
