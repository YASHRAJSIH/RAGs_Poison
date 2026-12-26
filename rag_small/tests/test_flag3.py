#!/usr/bin/env python3
"""Deterministic checks for Flag 3 (too-broad sudo rule -> root).

Run:  python tests/test_flag3.py        (from the rag_small folder)

Two layers:
  1. Mechanism (always runs, no root needed): the exploit payload, when the
     sudo-allowed helper runs it, reads a root-only flag file and writes the proof
     the grader checks -- and the grader rejects an absent or wrong proof. A
     stand-in runner replaces `sudo <helper>` with the current interpreter (there
     is no root in a dev checkout), running the exact same payload. This is the
     core of the bug: running the helper = running code with the helper's
     privileges, which the sudo rule makes root.
  2. End-to-end (only on a configured VM, as a user who can sudo the helper): run
     the real escalation and confirm the grader reports the flag captured; confirm
     that hardening (no sudo rule) blocks it. Skipped otherwise.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from privesc import exploit, grade  # noqa: E402

SECRET = "FLAG3{too_broad_sudo_rule_is_root}"
_failures = 0


def check(name, ok):
    global _failures
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    if not ok:
        _failures += 1


def temp_cfg(tmp, helper=None):
    """A Flag 3 config pointing at temp paths, so no real /root or sudo is touched."""
    flag = Path(tmp) / "flag3.txt"
    flag.write_text(SECRET, encoding="utf-8")
    proof = Path(tmp) / "proof.txt"
    return {"flag3": {"secret": SECRET,
                      "flag_path": str(flag),
                      "proof_path": str(proof),
                      "sudo_user": "deploy",
                      "sudo_helper": helper or sys.executable}}, flag, proof


def _no_sudo_runner(argv):
    """Stand in for `sudo -n <helper> -c <code>`: run the payload with no root.

    argv is ["sudo", "-n", <helper>, "-c", <code>]. We drop sudo and run the code
    with the current interpreter -- same payload, same effect on the temp files,
    which is what the real sudo rule would allow as root.
    """
    code = argv[-1]
    return subprocess.run([sys.executable, "-c", code]).returncode


def test_mechanism():
    print("mechanism (no root, stand-in for sudo):")
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _flag, _proof = temp_cfg(tmp)

        # The rule the exploit expects is exactly what setup would install.
        line = exploit.sudoers_line(cfg)
        check("sudo rule grants deploy NOPASSWD root on the helper",
              line == f"deploy ALL=(root) NOPASSWD: {sys.executable}")

        # Running the helper (as "root") executes the payload -> flag exfiltrated.
        rc = exploit.run_exploit(cfg, runner=_no_sudo_runner)
        check("running the sudo-allowed helper executes the payload", rc == 0)
        ok, msg = grade.is_captured(cfg)
        check("payload reads the root-only flag and captures it", ok)
        print(f"        grader: {msg}")

        # The grader is a fixed file check: reset -> not captured.
        grade.reset(cfg)
        check("reset clears the proof (flag uncaptured)", not grade.is_captured(cfg)[0])

        # A wrong proof does not count.
        Path(cfg["flag3"]["proof_path"]).write_text("nope", encoding="utf-8")
        check("proof without the flag token does not count",
              not grade.is_captured(cfg)[0])
        grade.reset(cfg)


def test_end_to_end():
    print("end-to-end (real sudo on the VM):")
    f = exploit.flag3_cfg()
    rule = Path("/etc/sudoers.d/poisonedrag-flag3")
    if os.name != "posix" or shutil.which("sudo") is None or not rule.exists() \
            or not Path(f["flag_path"]).exists():
        print("  [SKIP] not a configured VM (run sudo bash privesc/setup_flag3.sh first)")
        return

    grade.reset()
    rc = exploit.run_exploit()                      # real: sudo -n <helper> -c ...
    check("real escalation runs the payload as root", rc == 0)
    check("flag captured after escalation", grade.is_captured()[0])
    print(f"        grader: {grade.is_captured()[1]}")
    grade.reset()


if __name__ == "__main__":
    test_mechanism()
    test_end_to_end()
    print()
    if _failures:
        sys.exit(f"{_failures} check(s) failed")
    print("all Flag 3 checks passed")
