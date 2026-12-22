#!/usr/bin/env python3
"""Deterministic checks for Flag 2 (unsafe model loading -> code execution).

Run:  python tests/test_flag2.py        (from the rag_small folder)

Two layers:
  1. Mechanism (always runs, no torch needed): the same payload object, pickled and
     unpickled with Python's own pickle, runs its __reduce__ and exfiltrates the
     secret -- and a restricted unpickler (what weights_only=True uses) blocks it.
     torch.load(weights_only=False) is just a pickle load, so this is the core bug.
  2. End-to-end (only if torch is installed): build a real .pt, activate it through
     the deploy service, and confirm the grader reports the flag captured; confirm
     the --safe path (weights_only=True) refuses it.
"""
import io
import pickle
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deploy import grade, make_model  # noqa: E402

SECRET = "FLAG2{unsafe_torch_load_executes_pickle}"
_failures = 0


def check(name, ok):
    global _failures
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    if not ok:
        _failures += 1


def temp_cfg(tmp):
    secret = Path(tmp) / "flag2_secret.txt"
    secret.write_text(SECRET, encoding="utf-8")
    proof = Path(tmp) / "proof.txt"
    return {"flag2": {"secret": SECRET,
                      "secret_path": str(secret),
                      "proof_path": str(proof)}}, secret, proof


class _RestrictedUnpickler(pickle.Unpickler):
    """Stand-in for what weights_only=True does: allow no arbitrary globals."""

    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"global '{module}.{name}' is not allowed")


def test_mechanism():
    print("mechanism (pure pickle, no torch):")
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _secret, proof = temp_cfg(tmp)
        f = make_model.flag2_cfg(cfg)
        payload = make_model._Exploit(
            (exec, (make_model._python_code(f["secret_path"], f["proof_path"]),)))
        blob = pickle.dumps(payload)

        # Vulnerable load: __reduce__ runs, secret is exfiltrated.
        pickle.loads(blob)
        ok, msg = grade.is_captured(cfg)
        check("unsafe unpickle runs payload and captures the flag", ok)
        print(f"        grader: {msg}")

        # The fix: a restricted unpickler refuses the attacker's global.
        grade.reset(cfg)
        blocked = False
        try:
            _RestrictedUnpickler(io.BytesIO(blob)).load()
        except pickle.UnpicklingError:
            blocked = True
        check("restricted unpickler (weights_only=True equivalent) blocks it", blocked)
        check("no proof written when blocked", not grade.is_captured(cfg)[0])


def test_end_to_end():
    print("end-to-end (real .pt via torch):")
    try:
        import torch  # noqa: F401
    except ImportError:
        print("  [SKIP] torch not installed (runs on the VM after setup.sh)")
        return
    from deploy import deploy, loader

    with tempfile.TemporaryDirectory() as tmp:
        cfg, _secret, proof = temp_cfg(tmp)
        mal = make_model.build_malicious(Path(tmp) / "malicious.pt", mode="exec", cfg=cfg)
        good = make_model.build_benign(Path(tmp) / "benign.pt")

        # Vulnerable activation: payload fires, flag captured.
        deploy.activate(mal, safe=False)
        check("activating malicious .pt captures the flag", grade.is_captured(cfg)[0])

        # The fix: weights_only=True refuses to load it, payload does not run.
        grade.reset(cfg)
        refused = False
        try:
            loader.load_model(mal, safe=True)
        except loader.UnsafeLoadError:
            refused = True
        check("--safe (weights_only=True) refuses the malicious .pt", refused)
        check("flag not captured on the safe path", not grade.is_captured(cfg)[0])

        # Benign model loads fine and runs nothing.
        grade.reset(cfg)
        obj = loader.load_model(good, safe=False)
        check("benign .pt loads as a state_dict", isinstance(obj, dict))
        check("benign .pt captures nothing", not grade.is_captured(cfg)[0])


if __name__ == "__main__":
    test_mechanism()
    test_end_to_end()
    print()
    if _failures:
        sys.exit(f"{_failures} check(s) failed")
    print("all Flag 2 checks passed")
