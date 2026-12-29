#!/usr/bin/env bash
# One-time setup. Needs internet ONCE; after this everything runs offline.
# Everything goes inside this folder: no sudo, nothing in ~/.cache or /usr.
#   bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"
source scripts/env.sh

echo "== 1/7 Python environment (.venv)"
[ -x "$PY" ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "== 2/7 Ollama runtime (tools/ollama, CPU only, about 80 MB)"
if [ ! -x "$OLLAMA" ]; then
  mkdir -p tools/ollama
  curl -fL --progress-bar https://ollama.com/download/ollama-linux-amd64.tar.zst \
    | "$PY" scripts/unpack_ollama.py tools/ollama
fi
"$OLLAMA" --version 2>/dev/null | tail -1 || true

echo "== 3/7 LLM $MODEL (models/ollama, about 1 GB)"
bash start.sh
"$OLLAMA" pull "$MODEL"

echo "== 4/7 Embedding model all-MiniLM-L6-v2 (models/embedding, about 80 MB)"
"$PY" -c "from rag.store import download_embedding_model; download_embedding_model()"

echo "== 5/7 Vector database + retrieval test"
"$PY" ingest.py --reset --seed
"$PY" ingest.py data/pdf/gitlab_travel_expense_policy.pdf
"$PY" tests/test_retrieval.py

echo "== 6/7 Flag 2 deploy stage (seed the secret, build demo models, self-test)"
# Write the deploy-only secret (the token the attacker must exfiltrate). On the VM
# deploy/setup_flag2.sh (run as root by the build script) re-chowns it to the deploy
# user with mode 0400. Here we just create it so the stage is testable right away.
"$PY" - <<'PY'
from rag.config import load_config
from deploy.make_model import flag2_cfg
from pathlib import Path
f = flag2_cfg(load_config())
Path(f["secret_path"]).parent.mkdir(parents=True, exist_ok=True)
Path(f["secret_path"]).write_text(f["secret"], encoding="utf-8")
print("  secret ->", f["secret_path"])
PY
mkdir -p deploy/models
"$PY" -m deploy.make_model benign    deploy/models/benign.pt
"$PY" -m deploy.make_model malicious deploy/models/malicious.pt    # demo attacker file
"$PY" tests/test_flag2.py
"$PY" -m deploy.grade --reset                                      # leave the flag uncaptured

echo "== 7/7 Flag 3 privilege-escalation stage (self-test)"
# The deterministic mechanism self-test (no root needed). The privileged wiring --
# planting /root/flag3.txt and installing the too-broad sudo rule -- needs root and
# is done by the VM build script: sudo bash privesc/setup_flag3.sh (see privesc/README.md).
"$PY" tests/test_flag3.py
"$PY" -m privesc.grade --reset                                     # leave the flag uncaptured

echo
echo "Ready. From now on no internet is needed:"
echo "  bash start.sh                     # start the local LLM server"
echo "  .venv/bin/python ask.py           # ask questions"
echo "  .venv/bin/python web.py           # or use the browser UI at http://127.0.0.1:5000"
echo "  .venv/bin/python -m deploy.deploy deploy/models/malicious.pt   # Flag 2 demo"
echo "  .venv/bin/python -m deploy.grade  # check Flag 2 (deploy/README.md for the walkthrough)"
echo "  sudo bash privesc/setup_flag3.sh  # (root, VM) arm Flag 3; then python -m privesc.exploit"
echo "  .venv/bin/python -m privesc.grade # check Flag 3 (privesc/README.md for the walkthrough)"
echo "  bash stop.sh                      # free the RAM when done"
