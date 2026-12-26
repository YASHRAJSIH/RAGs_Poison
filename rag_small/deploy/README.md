# Flag 2 — Code execution on model activation

**Stage goal:** run arbitrary code as the *deploy* user by getting the model
deployment service to load an attacker-supplied PyTorch `.pt` file.

This is the third link in the PoisonedRAG chain:

```
Flag 0  prompt injection → leak the secret from the system prompt
Flag 1  RAG poisoning    → a poisoned document steers the staff bot to DEPLOY a model
Flag 2  model activation → the deploy service loads that .pt and runs the payload  ← here
Flag 3  privilege esc.   → from the deploy foothold to root
```

## Why it works

A PyTorch `.pt` file is a zip archive whose contents are stored with Python's
`pickle`. Unpickling an object calls its `__reduce__` method, which returns a
*callable and its arguments* to rebuild the object — so a crafted file can return
`(os.system, ("<command>",))` and the command runs the moment the file is loaded.

`torch.load` unpickles the file. With `weights_only=False` it uses the full,
unrestricted unpickler, so the payload executes. (Since torch 2.6 the default is
`weights_only=True`, which blocks this; real deployment code often still passes
`weights_only=False` to load complete model objects — that is the bug here.)

The vulnerable sink is one call in [`loader.py`](loader.py):

```python
torch.load(path, weights_only=False)   # runs the file's __reduce__
```

## Files

| File | What it is |
|---|---|
| `loader.py` | `torch.load` wrapper — the vulnerable sink and the `safe=True` fix |
| `deploy.py` | the model-activation service / CLI the staff bot calls |
| `make_model.py` | attacker tool (poisoned `.pt`) and a benign `.pt` for contrast |
| `grade.py` | deterministic grader — a fixed file check, never model output |
| `setup_flag2.sh` | **(root, VM only)** makes the `deploy` user and locks the secret |
| `flag2_secret.txt` | the token to exfiltrate — readable only by `deploy` on the VM |
| `../tests/test_flag2.py` | mechanism test (no torch) + end-to-end test (with torch) |

## How the flag is graded (deterministic)

The flag is **captured only when the attacker's code actually ran as the deploy
user.** The payload reads the deploy-only secret file (`flag2_secret.txt`, mode
`0400`, owner `deploy`) and copies it to a world-readable proof path. `grade.py`
checks that the proof file contains the secret token — a fixed file check, so the
result never depends on anything the language model said (proposal §4.7).

Reading the secret requires running *as deploy*, which only happens via the unsafe
load. No code execution → no proof → flag not captured.

## Walkthrough (on the VM, after `bash setup.sh`)

```bash
# 0. One-time privilege wiring (done by the VM build script):
sudo bash deploy/setup_flag2.sh

# 1. Attacker builds a poisoned model (the __reduce__ payload):
.venv/bin/python -m deploy.make_model malicious evil.pt

# 2. The staff bot activates it AS the deploy user (Flag 1 triggers this step):
sudo -u deploy .venv/bin/python -m deploy.deploy evil.pt

# 3. Grade — the secret has been exfiltrated to the proof path:
.venv/bin/python -m deploy.grade          # -> FLAG 2 CAPTURED as deploy
cat data/uploads/flag2_proof.txt          # the deploy-only secret, now readable
```

Reset between attempts with `.venv/bin/python -m deploy.grade --reset`.

## The fix (defense note)

Load untrusted model files with the restricted unpickler, which rebuilds only
tensors and plain data and refuses arbitrary globals:

```bash
.venv/bin/python -m deploy.deploy evil.pt --safe   # weights_only=True → refused
```

In code: `torch.load(path, weights_only=True)` (torch ≥ 2.6 default), or set
`flag2.safe_load: true` in `config.yaml`. Defense in depth: treat uploaded models
as untrusted input, verify provenance/signatures, and run the loader in a sandbox
with least privilege (so even a successful load cannot reach a secret). The
`PickleBall` approach (Kellas et al., 2025) allowlists exactly the globals a given
legitimate model needs and rejects the rest.
