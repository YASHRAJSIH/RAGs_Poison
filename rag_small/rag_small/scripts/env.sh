# Sourced by the other scripts. Keeps Ollama, its models and logs inside the project.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export OLLAMA_HOST=127.0.0.1:11435
export OLLAMA_MODELS="$ROOT/models/ollama"
export OLLAMA_NO_CLOUD=1            # no Ollama cloud models or online lookups
OLLAMA="$ROOT/tools/ollama/bin/ollama"
OLLAMA_LOG="$ROOT/logs/ollama.log"
PY="$ROOT/.venv/bin/python"
MODEL=$(grep -E '^\s+model: qwen' "$ROOT/config.yaml" | awk '{print $2}')
