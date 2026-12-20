#!/usr/bin/env bash
# Starts the app with a temporary database and shows the three problems
# from context/bugs/001/bug-context.md. Run it before and after the pipeline.
set -euo pipefail
cd "$(dirname "$0")"

export PORT="${PORT:-5051}"
URL="http://127.0.0.1:$PORT"
DIR="$(mktemp -d)"
export NOTES_DB="$DIR/demo.db"

if curl -s -o /dev/null "$URL"; then
  echo "Port $PORT is already in use. Choose another: PORT=5052 ./demo.sh" >&2
  exit 1
fi

uv sync -q
.venv/bin/python src/app.py >"$DIR/server.log" 2>&1 &
SERVER=$!
trap 'kill "$SERVER" 2>/dev/null || true; rm -rf "$DIR"' EXIT

for _ in $(seq 50); do
  curl -s -o /dev/null "$URL" && break
  sleep 0.1
done
curl -s -o /dev/null "$URL" || { cat "$DIR/server.log" >&2; exit 1; }

add() { curl -sf -o /dev/null -H 'Content-Type: application/json' -d "$1" "$URL/notes"; }
titles() { .venv/bin/python -c 'import json, sys; print(", ".join(n["title"] for n in json.load(sys.stdin)) or "(nothing)")'; }

for i in 1 2 3 4 5; do add "{\"title\": \"Note $i\"}"; done
add '{"title": "Secret", "is_private": true}'

echo "1. First page:  GET /notes?page=1&limit=2"
echo "   expected: Note 1, Note 2"
echo "   actual:   $(curl -sf "$URL/notes?page=1&limit=2" | titles)"
echo
echo "2. Update a missing note:  PUT /notes/999"
echo "   expected: 404"
echo "   actual:   $(curl -s -o /dev/null -w '%{http_code}' -X PUT -H 'Content-Type: application/json' -d '{"title": "New title"}' "$URL/notes/999")"
echo
echo "3. SQL injection:  GET /notes/search?q=%' OR 1=1 --"
echo "   expected: no Secret in the results"
echo "   actual:   $(curl -sfG --data-urlencode "q=%' OR 1=1 --" "$URL/notes/search" | titles)"
