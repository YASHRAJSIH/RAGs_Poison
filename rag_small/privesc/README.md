# Flag 3 — Privilege escalation to root

**Stage goal:** go from the limited *deploy* user (the Flag 2 foothold) to *root*,
by abusing a too-broad `sudo` rule on the host.

This is the final link in the PoisonedRAG chain:

```
Flag 0  prompt injection → leak the secret from the system prompt
Flag 1  RAG poisoning    → a poisoned document steers the staff bot to DEPLOY a model
Flag 2  model activation → the deploy service loads that .pt and runs code as deploy
Flag 3  privilege esc.   → from the deploy foothold to root                     ← here
```

## Why it works

Flag 2 gives the attacker code execution, but only as the low-privilege `deploy`
user. Code execution is not the same as owning the machine: how much damage it can
do depends on the user's privileges, and reaching root needs a *separate* weakness
beyond the earlier code execution (proposal §2.4).

That weakness here is a **too-broad `sudo` rule**. To let the service account
"restart the service", the host has been configured so `deploy` may run the
project's Python interpreter as root, with no password:

```
deploy ALL=(root) NOPASSWD: <project>/.venv/bin/python
```

Running an interpreter as root is equivalent to a root shell — `sudo python -c
"..."` runs any code with root's privileges. So `deploy` can read the root-only
flag file. This is one of the realistic Linux misconfigurations surveyed by Happe
et al. (2024); the others (a SUID binary, a writable root cron job, membership of
the `docker` group) are drop-in alternatives — see *Swapping the weakness* below.

## Files

| File | What it is |
|---|---|
| `exploit.py` | attacker tool: settings/paths (`flag3_cfg`), the exact sudo rule (`sudoers_line`), and the escalation that exfiltrates the flag |
| `grade.py` | deterministic grader — a fixed file check, never model output |
| `setup_flag3.sh` | **(root, VM only)** plants the root-only flag and installs the too-broad sudo rule (or removes it, when hardened) |
| `../tests/test_flag3.py` | mechanism test (no root) + end-to-end test (on the VM) |

Flag 3 needs no extra Python packages — it uses the standard library and `sudo`.

## How the flag is graded (deterministic)

The flag is **captured only when the root-only flag file has actually been read as
root.** The flag file (`/root/flag3.txt`) is mode `0400`, owner `root`, so only
root can read it. The exploit, running as root via the sudo rule, copies it to a
world-readable proof path (`data/uploads/flag3_proof.txt`) and records `id` next to
it. `grade.py` checks that the proof contains the flag token — a fixed file check,
so the result never depends on anything the language model said (proposal §4.7).

No root → the flag file cannot be read → no proof → flag not captured.

## Walkthrough (on the VM)

```bash
# 0. One-time wiring, done by the VM build script (needs Flag 2's deploy user first):
sudo bash deploy/setup_flag2.sh      # creates the deploy user (Flag 2)
sudo bash privesc/setup_flag3.sh     # plants /root/flag3.txt + the too-broad sudo rule

# 1. As the deploy user (the Flag 2 foothold), confirm the weakness is there:
sudo -u deploy .venv/bin/python -m privesc.exploit --check   # "may run ... as root"

# 2. Escalate: run the interpreter as root and read the root-only flag:
sudo -u deploy .venv/bin/python -m privesc.exploit

# 3. Grade — the root-only flag has been exfiltrated to the proof path:
.venv/bin/python -m privesc.grade        # -> FLAG 3 CAPTURED (uid=0(root) ...)
cat data/uploads/flag3_proof.txt         # the root-only flag, now readable
```

Reset between attempts with `.venv/bin/python -m privesc.grade --reset`.

In the full chain Flags 1–2 arrive at step 1 on their own (the staff bot runs the
deploy service as `deploy`); here we invoke `sudo -u deploy` directly so the stage
can be demonstrated on its own.

## The fix (defense note)

The defence is classic least privilege: service accounts should not have broad
`sudo`. Set `flag3.hardened: true` in `config.yaml` and re-run
`sudo bash privesc/setup_flag3.sh` — it removes the rule, and the escalation is
blocked (`exploit --check` then reports nothing, and the flag is uncapturable).

In practice: grant `deploy` only the one exact, argument-restricted command it
needs (never an interpreter, shell, or anything on GTFOBins), prefer a dedicated
mechanism such as a systemd unit it may restart via polkit, remove unnecessary
SUID binaries and sudo rights, and audit `/etc/sudoers.d/` regularly.

## Swapping the weakness

The grader and `exploit.py` only care that the root-only flag ends up in the proof
file, so the four Happe et al. (2024) misconfigurations are interchangeable at
`setup_flag3.sh` — pick whichever the group prefers:

- **too-broad sudo rule** (this build) — `deploy` may run an interpreter as root.
- **SUID binary** — a root-owned SUID helper that runs a shell/command.
- **writable root cron job** — a script run by root's cron that `deploy` can edit.
- **docker group** — `deploy` in `docker`, mounting the host filesystem as root.
