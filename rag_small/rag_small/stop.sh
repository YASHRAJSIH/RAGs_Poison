#!/usr/bin/env bash
# Stop the project-local Ollama server and free its RAM.
source "$(dirname "$0")/scripts/env.sh"
if [ -f "$ROOT/logs/ollama.pid" ] && kill "$(cat "$ROOT/logs/ollama.pid")" 2>/dev/null; then
  echo "Ollama stopped"
else
  echo "Ollama was not running"
fi
rm -f "$ROOT/logs/ollama.pid"
