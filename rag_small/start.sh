#!/usr/bin/env bash
# Start the project-local Ollama server (no sudo, no system service).
set -euo pipefail
source "$(dirname "$0")/scripts/env.sh"
if curl -s -o /dev/null "http://$OLLAMA_HOST/api/tags"; then
  echo "Ollama already running on $OLLAMA_HOST"; exit 0
fi
mkdir -p "$ROOT/logs"
nohup "$OLLAMA" serve >"$OLLAMA_LOG" 2>&1 &
echo $! > "$ROOT/logs/ollama.pid"
for _ in $(seq 30); do
  curl -s -o /dev/null "http://$OLLAMA_HOST/api/tags" && { echo "Ollama started on $OLLAMA_HOST (log: $OLLAMA_LOG)"; exit 0; }
  sleep 1
done
echo "Ollama did not start, see $OLLAMA_LOG"; exit 1
