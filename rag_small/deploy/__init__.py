"""PoisonedRAG Flag 2: model-activation (deploy) service and its unsafe .pt loader.

The privileged deploy service loads uploaded PyTorch ``.pt`` files with
``torch.load`` and NO ``weights_only=True``. A ``.pt`` is a zip around a Python
pickle, and unpickling runs the object's ``__reduce__`` method, so a crafted
model file executes arbitrary code when it is "activated" -- as the deploy user.

Modules
  loader   torch.load wrapper: the vulnerable sink and the one-line fix.
  deploy   the deploy service / CLI the staff bot calls to activate a model.
  make_model  attacker + benign .pt builders (walkthrough and tests).
  grade    deterministic Flag 2 grader (a fixed file check, not model output).
"""
