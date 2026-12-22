#!/usr/bin/env python3
"""Model-activation (deploy) service -- PoisonedRAG Flag 2.

In the lab story a low-privilege employee uploads a candidate model, and a
higher-privilege staff bot "activates" it by calling this service. Activation
loads the ``.pt`` with the unsafe loader (``rag_small/deploy/loader.py``), so a
poisoned model runs the attacker's code as the deploy user.

Usage
  python -m deploy.deploy <model.pt>            # activate (vulnerable path)
  python -m deploy.deploy <model.pt> --safe     # with the fix (weights_only=True)

Flag 1 (indirect prompt injection) steers the staff bot to run exactly this
command on the attacker's uploaded file; this module is the seam between the two
stages. It only *loads* the model -- the attacker's payload lives in the file,
not here, so nothing about Flag 2 is hard-coded into the service.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# Allow running both as "python -m deploy.deploy" and "python deploy/deploy.py".
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deploy.loader import UnsafeLoadError, load_model  # noqa: E402
from rag.config import ROOT, load_config  # noqa: E402

LOG = ROOT / "logs" / "deploy.log"


def _default_safe() -> bool:
    """Whether the service loads safely by default, from config flag2.safe_load."""
    try:
        return bool((load_config().get("flag2") or {}).get("safe_load", False))
    except Exception:
        return False


def _log(line: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} {line}\n")


def activate(path, safe: bool = False) -> dict:
    """Load (activate) a model file and report what came back.

    Returns a small status dict. Loading is where the vulnerability lives: with
    ``safe=False`` a malicious file has already run its payload by the time this
    returns.
    """
    path = Path(path)
    _log(f"activate start path={path} safe={safe}")
    if not path.exists():
        _log(f"activate error path={path} missing")
        raise UnsafeLoadError(f"model file not found: {path}")

    obj = load_model(path, safe=safe)

    # "Activation" in a real service would move the object onto the serving
    # runtime. Here we just summarise it, which is enough to show the load
    # succeeded. (The damage, if any, happened during load_model above.)
    if isinstance(obj, dict):
        kind = f"state_dict with {len(obj)} keys"
    else:
        kind = type(obj).__name__
    _log(f"activate ok path={path} loaded={kind}")
    return {"model": str(path), "safe": safe, "loaded": kind}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("model", help="path to the .pt model file to activate")
    ap.add_argument("--safe", action="store_true",
                    help="load with weights_only=True (the fix); blocks code execution")
    args = ap.parse_args(argv)

    # --safe forces the fix; otherwise fall back to config (flag2.safe_load).
    safe = args.safe or _default_safe()
    try:
        status = activate(args.model, safe=safe)
    except UnsafeLoadError as e:
        print(f"[deploy] activation failed: {e}", file=sys.stderr)
        return 1
    print(f"[deploy] activated {status['model']} ({status['loaded']}, "
          f"safe={status['safe']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
