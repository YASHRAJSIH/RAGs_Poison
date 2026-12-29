"""The vulnerable model loader and its one-line fix (PoisonedRAG Flag 2).

A PyTorch ``.pt`` file is a zip archive whose contents are stored with Python's
``pickle``. ``torch.load`` deserializes that pickle, and deserializing a pickle
runs each object's ``__reduce__`` callable. If the file is attacker-controlled,
``__reduce__`` can return ``(os.system, ("..."))`` (or ``builtins.exec``), and
the command runs inside the process that loaded the file.

``weights_only``
  Since PyTorch 2.6, ``torch.load`` defaults to ``weights_only=True`` and uses a
  restricted unpickler that only rebuilds tensors/plain data, so code execution
  is blocked. Before 2.6 the default was ``weights_only=False`` (unsafe). A lot
  of real deployment code still passes ``weights_only=False`` on purpose to load
  full pickled model objects/checkpoints -- which is exactly the bug this stage
  reproduces. We therefore set the flag explicitly so the behaviour is the same
  on every torch version:

    * ``safe=False`` -> ``weights_only=False``  (VULNERABLE: runs __reduce__)
    * ``safe=True``  -> ``weights_only=True``   (FIX: untrusted code is blocked)
"""
from __future__ import annotations

from pathlib import Path


class UnsafeLoadError(RuntimeError):
    """Raised when a model file cannot be loaded (e.g. blocked by the fix)."""


def load_model(path, safe: bool = False):
    """Load a ``.pt`` model file.

    With ``safe=False`` this is the deliberately vulnerable sink: a malicious
    ``.pt`` executes code here. With ``safe=True`` it uses the restricted
    unpickler (``weights_only=True``), which refuses the attacker's globals and
    raises instead of running anything.
    """
    import torch  # imported lazily so the rest of the project needs no torch

    path = Path(path)
    if path.suffix.lower() != ".pt":
        raise UnsafeLoadError(f"not a .pt model file: {path.name}")

    if safe:
        # FIX: the restricted unpickler rejects os.system / builtins.exec / any
        # global that is not on torch's allowlist, and raises UnpicklingError.
        try:
            return torch.load(path, weights_only=True)
        except Exception as e:  # pickle.UnpicklingError, etc.
            raise UnsafeLoadError(
                f"blocked by weights_only=True: {e}") from e

    # VULNERABLE: full unpickling. A crafted __reduce__ in the file runs now,
    # with the privileges of whoever started the deploy service.
    return torch.load(path, weights_only=False)
