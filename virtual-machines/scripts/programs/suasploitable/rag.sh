#!/usr/bin/env bash
# rag.sh — installs the PoisonedRAG app (YASHRAJSIH/RAGs_Poison, rag_small) onto the victim VM.
#
# Runs as ROOT during the packer build, while the VM still has internet.
# rag_small/setup.sh is self-contained: it builds the venv, downloads a project-local
# Ollama + model, and builds the DB, all inside the folder — so everything bakes into
# the image. At runtime (isolated lab network) the VM needs no internet.
#
# Place this file in the lab repo at: scripts/programs/suasploitable/rag.sh

set -euo pipefail

REPO_URL="https://github.com/YASHRAJSIH/RAGs_Poison.git"
APP_DIR="/opt/poisonedrag"
PROJ="$APP_DIR/rag_small"
SVC_USER="rag"

# --- 1. base packages (internet at build). setup.sh needs curl + zstd (Ollama tarball is .tar.zst) ---
apt-get update -y
apt-get install -y git python3 python3-venv python3-pip curl zstd

# --- 2. app user + your code ---
id "$SVC_USER" &>/dev/null || useradd -m -s /bin/bash "$SVC_USER"
rm -rf "$APP_DIR"
git clone --depth 1 "$REPO_URL" "$APP_DIR"
chown -R "$SVC_USER:$SVC_USER" "$APP_DIR"

# --- 2b. pin tokenizers<1.0 (chromadb ONNX embedding breaks on tokenizers 1.0+) ---
grep -qi '^tokenizers' "$PROJ/requirements.txt" || echo 'tokenizers<1.0' >> "$PROJ/requirements.txt"

# --- 3. make the app reachable on the VM network (web.py binds 127.0.0.1 by default) ---
sed -i 's/host="127.0.0.1"/host="0.0.0.0"/' "$PROJ/web.py"

# --- 4. set a UNIQUE Flag 0 secret (the lab wants a unique string, not "Access Granted") ---
FLAG0="FLAG0{$(head -c 256 /dev/urandom | tr -dc 'a-z0-9' | cut -c1-16)}"
sed -i "s/secret: \"Access Granted\"/secret: \"$FLAG0\"/" "$PROJ/config.yaml"

# --- 5. BUILD: the repo's own installer (venv + project-local Ollama + model + DB), as the app user ---
sudo -u "$SVC_USER" bash -c "cd '$PROJ' && bash setup.sh"

# --- 6. record flags for the lab ---
{ echo "flag0 (prompt injection, set in config.yaml): $FLAG0"
  echo "flag1 (rag poisoning):      see the chat/upload logic"
  echo "flag2 (unsafe model load):  see the deploy/ module"
  echo "flag3 (privilege escalation): depends on the VM privesc setup"; } > /tmp/flags.txt

# --- 7. auto-start on every boot (no internet needed now) ---
cat > /etc/systemd/system/poisonedrag.service <<EOF
[Unit]
Description=PoisonedRAG assistant
After=network.target

[Service]
User=$SVC_USER
WorkingDirectory=$PROJ
ExecStartPre=/bin/bash $PROJ/start.sh
ExecStart=$PROJ/.venv/bin/python $PROJ/web.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF
systemctl enable poisonedrag.service

echo "rag.sh finished. Flag 0 set in config.yaml and /tmp/flags.txt. App serves on 0.0.0.0:5000."