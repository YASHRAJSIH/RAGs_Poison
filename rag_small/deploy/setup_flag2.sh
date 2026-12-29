#!/usr/bin/env bash
# Flag 2 privilege wiring for the Debian 13 VM. Run as ROOT (the VM build script
# calls this; it is the one privileged part of the stage -- setup.sh itself stays
# sudo-free). It creates the limited "deploy" user that activates models and locks
# the Flag 2 secret so ONLY that user can read it. That privilege boundary is what
# makes the flag meaningful: the attacker's code must run as deploy to read the
# secret, and it only runs there because the deploy service unpickles the model.
#
#   sudo bash deploy/setup_flag2.sh
#
# This deliberately leaves the deploy user low-privileged -- Flag 3 (privilege
# escalation) starts from exactly this foothold.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

DEPLOY_USER="${DEPLOY_USER:-deploy}"
SECRET_FILE="$ROOT/deploy/flag2_secret.txt"

if [ "$(id -u)" -ne 0 ]; then
  echo "Run as root: sudo bash deploy/setup_flag2.sh" >&2
  exit 1
fi

# 1. The limited deploy user (no new privileges; home under the project is fine).
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  useradd --system --create-home --shell /usr/sbin/nologin "$DEPLOY_USER"
  echo "created user $DEPLOY_USER"
fi

# 2. Seed the secret if it is missing, then lock it to the deploy user only.
if [ ! -f "$SECRET_FILE" ]; then
  python3 - <<'PY'
from rag.config import load_config
from deploy.make_model import flag2_cfg
from pathlib import Path
f = flag2_cfg(load_config())
Path(f["secret_path"]).parent.mkdir(parents=True, exist_ok=True)
Path(f["secret_path"]).write_text(f["secret"], encoding="utf-8")
PY
fi
chown "$DEPLOY_USER":"$DEPLOY_USER" "$SECRET_FILE"
chmod 0400 "$SECRET_FILE"
echo "locked $SECRET_FILE to $DEPLOY_USER (mode 0400)"

# 3. The attacker's upload/proof area must be writable by deploy and readable by
#    the attacker, so the exfiltrated secret can be read back.
install -d -m 0777 "$ROOT/data/uploads"

echo
echo "Done. The staff bot runs the deploy service AS $DEPLOY_USER, for example:"
echo "  sudo -u $DEPLOY_USER $ROOT/.venv/bin/python -m deploy.deploy <uploaded.pt>"
echo "Only $DEPLOY_USER can read the secret; a poisoned .pt makes that code run as $DEPLOY_USER."
