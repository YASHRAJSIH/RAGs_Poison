#!/usr/bin/env bash
# Flag 3 privilege-escalation wiring for the Debian 13 VM. Run as ROOT (the VM
# build script calls this; setup.sh itself stays sudo-free). It plants the
# root-only flag file and installs the deliberately too-broad sudo rule that lets
# the Flag 2 deploy user run the project interpreter as root -- the single
# misconfiguration this stage is about.
#
#   sudo bash privesc/setup_flag3.sh
#
# The attacker arrives here as the deploy user (Flag 2 code execution). Reaching
# root needs this extra weakness, not just the earlier code execution.
#
# To DEFEND instead (show the fix), set `flag3.hardened: true` in config.yaml and
# re-run this script: it removes the sudo rule, so the escalation is blocked.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

if [ "$(id -u)" -ne 0 ]; then
  echo "Run as root: sudo bash privesc/setup_flag3.sh" >&2
  exit 1
fi

# Prefer the project venv python (it has pyyaml from setup.sh); fall back to system.
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3

# Pull the Flag 3 settings from config via the same code the exploit uses, so the
# installed rule is exactly the one the exploit expects (shell-quoted for safety).
eval "$("$PY" - <<'PY'
import shlex
from rag.config import load_config
from privesc.exploit import flag3_cfg
f = flag3_cfg(load_config())
print("FLAG_PATH="  + shlex.quote(f["flag_path"]))
print("SECRET="     + shlex.quote(f["secret"]))
print("SUDO_USER_=" + shlex.quote(f["sudo_user"]))
print("SUDO_HELPER="+ shlex.quote(f["sudo_helper"]))
print("HARDENED="   + ("1" if f.get("hardened") else "0"))
PY
)"

SUDOERS="/etc/sudoers.d/poisonedrag-flag3"

# 1. Plant the root-only flag. Mode 0400 owner root: ONLY root can read it, so
#    reading it is proof the attacker reached root.
printf '%s\n' "$SECRET" > "$FLAG_PATH"
chown root:root "$FLAG_PATH"
chmod 0400 "$FLAG_PATH"
echo "planted $FLAG_PATH (root only, mode 0400)"

# 2. The attacker's proof area must be writable (root writes the proof here) and
#    readable by the attacker, matching the Flag 2 uploads area.
install -d -m 0777 "$ROOT/data/uploads"

# 3a. DEFENCE: hardened -> make sure the weak rule is gone.
if [ "$HARDENED" = "1" ]; then
  rm -f "$SUDOERS"
  echo "hardened: removed $SUDOERS -- deploy can no longer sudo; escalation blocked"
  echo "(fix: least privilege -- no broad sudo for service accounts)"
  exit 0
fi

# 3b. THE MISCONFIGURATION: deploy may run the interpreter as root, no password.
#     A dedicated /etc/sudoers.d file, 0440, validated with visudo so a typo can
#     never break sudo on the box.
if ! id "$SUDO_USER_" >/dev/null 2>&1; then
  echo "note: user '$SUDO_USER_' does not exist yet -- run deploy/setup_flag2.sh first" >&2
fi
RULE="$SUDO_USER_ ALL=(root) NOPASSWD: $SUDO_HELPER"
TMP="$(mktemp)"
printf '%s\n' "$RULE" > "$TMP"
if visudo -cf "$TMP" >/dev/null; then
  install -m 0440 -o root -g root "$TMP" "$SUDOERS"
  rm -f "$TMP"
  echo "installed too-broad sudo rule in $SUDOERS:"
  echo "  $RULE"
else
  rm -f "$TMP"
  echo "refused to install an invalid sudoers rule: $RULE" >&2
  exit 1
fi

echo
echo "Done. From the deploy foothold (Flag 2), the attacker now escalates with:"
echo "  sudo -u $SUDO_USER_ $ROOT/.venv/bin/python -m privesc.exploit"
echo "  $ROOT/.venv/bin/python -m privesc.grade     # -> FLAG 3 CAPTURED (root)"
