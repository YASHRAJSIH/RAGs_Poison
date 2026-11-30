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

echo "== 4/5 Embedding model all-MiniLM-L6-v2 (models/embedding, about 80 MB)"
"$PY" -c "from rag.store import download_embedding_model; download_embedding_model()"

echo "== 5/5 Vector database + retrieval test"
"$PY" ingest.py --reset --seed
"$PY" ingest.py data/pdf/gitlab_travel_expense_policy.pdf
"$PY" tests/test_retrieval.py

echo
echo "Ready. From now on no internet is needed:"
echo "  bash start.sh                     # start the local LLM server"
echo "  .venv/bin/python ask.py           # ask questions"
echo "  .venv/bin/python web.py           # or use the browser UI at http://127.0.0.1:5000"
echo "  bash stop.sh                      # free the RAM when done"
