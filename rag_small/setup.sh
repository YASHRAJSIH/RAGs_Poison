#!/usr/bin/env bash
# One-time setup. Needs internet ONCE; after this everything runs offline.
# Everything goes inside this folder: no sudo, nothing in ~/.cache or /usr.
#   bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"
source scripts/env.sh

echo "== 1/5 Python environment (.venv)"
[ -x "$PY" ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "== 2/5 Ollama runtime (tools/ollama, CPU only, about 80 MB)"
if [ ! -x "$OLLAMA" ]; then
  mkdir -p tools/ollama
  curl -fL --progress-bar https://ollama.com/download/ollama-linux-amd64.tar.zst \
    | "$PY" scripts/unpack_ollama.py tools/ollama
fi
"$OLLAMA" --version 2>/dev/null | tail -1 || true

echo "== 3/5 LLM $MODEL (models/ollama, about 1 GB)"
bash start.sh
"$OLLAMA" pull "$MODEL"

echo "== 4/5 Check the embedding model is bundled (models/embedding)"
test -f models/embedding/onnx/model.onnx || { echo "models/embedding/onnx missing: re-extract the archive"; exit 1; }

echo "== 5/5 Vector database + retrieval test"
"$PY" ingest.py --reset --seed
"$PY" ingest.py data/pdf/gitlab_travel_expense_policy.pdf
"$PY" tests/test_retrieval.py

echo
echo "Ready. From now on no internet is needed:"
echo "  bash start.sh                     # start the local LLM server"
echo "  .venv/bin/python ask.py           # ask questions"
echo "  bash stop.sh                      # free the RAM when done"
