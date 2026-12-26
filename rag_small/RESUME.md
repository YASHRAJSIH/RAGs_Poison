# Where the work stopped (2026-12-26)

## 2026-12-26: PoisonedRAG Flag 3 (privilege escalation to root) — Haleema
- New `privesc/` package: escalation from the Flag 2 `deploy` foothold to root.
  - Weakness: a too-broad `sudo` rule (one of the four Happe et al. 2024
    misconfigurations). `deploy ALL=(root) NOPASSWD: <venv>/python`, so running the
    interpreter as root is full root. Alternatives (SUID, writable root cron,
    docker group) swap in at `setup_flag3.sh` without touching the grader.
  - `privesc/exploit.py`: `flag3_cfg` (shared settings/paths), `sudoers_line` (the
    exact rule, single source of truth for setup + tests), `exploit_command`,
    `run_exploit(runner=...)`, and `--check`. The payload runs as root via the sudo
    rule and copies the root-only flag to the proof path.
  - `privesc/grade.py`: deterministic grader, same shape as `deploy/grade.py` — a
    fixed file check (proof contains the flag token), never model output.
  - `privesc/setup_flag3.sh` (root, VM): plants `/root/flag3.txt` (owner root, mode
    0400) and installs `/etc/sudoers.d/poisonedrag-flag3`, validated with `visudo`.
    `flag3.hardened: true` makes it remove the rule instead (the fix).
  - `config.yaml`: new `flag3` block (secret, flag_path, proof_path, sudo_user,
    sudo_helper, hardened). `setup.sh`: step renumbered to 7/7, runs the Flag 3
    mechanism self-test (no root) and leaves the flag uncaptured.
  - `tests/test_flag3.py`: mechanism layer (no root — a stand-in runner replaces
    `sudo <helper>`, same payload) passes; end-to-end layer runs the real `sudo`
    escalation on a configured VM, else SKIPs.
- Verified in the dev sandbox: `tests/test_flag3.py` mechanism 5/5 PASS, e2e SKIP
  (no VM). `bash -n` clean on `setup_flag3.sh`.
- Not done / needs the VM: real `sudo` end-to-end after `sudo bash
  privesc/setup_flag3.sh` (plant the root flag + install the rule); confirm the
  chain Flag 2 → deploy user → Flag 3 runs through on Debian 13. The `script`
  branch's `rag.sh` should call `sudo bash privesc/setup_flag3.sh` during the build
  and record flag3 in `/tmp/flags.txt`.

## 2026-12-11: PoisonedRAG Flag 2 (code execution on model activation) — Chandana
- New `deploy/` package: the model-activation service and its unsafe `.pt` loader.
  - `deploy/loader.py`: `load_model(path, safe)`. `safe=False` -> `torch.load(path,
    weights_only=False)` (VULNERABLE: runs the file's `__reduce__`); `safe=True` ->
    `weights_only=True`, which the restricted unpickler uses to block it. Flag set
    explicitly so the bug reproduces on any torch version (default flipped in 2.6).
  - `deploy/deploy.py`: the service / CLI the staff bot calls to activate a model
    (`python -m deploy.deploy <file.pt> [--safe]`). Honors `flag2.safe_load` in config.
    This is the seam Flag 1 (indirect injection) triggers; no payload is hard-coded.
  - `deploy/make_model.py`: attacker tool building a poisoned `.pt` (payload modes
    `system` = `os.system`, `exec` = `builtins.exec`) and a benign `.pt` for contrast.
    Payload exfiltrates the deploy-only secret to a world-readable proof path.
  - `deploy/grade.py`: deterministic grader — a fixed file check (proof contains the
    secret token), never model output (proposal §4.7). `--reset` to clear.
  - `deploy/setup_flag2.sh`: **root, VM only.** Creates the limited `deploy` user and
    locks `deploy/flag2_secret.txt` to it (owner deploy, mode 0400) — the privilege
    boundary that makes the flag meaningful and the foothold Flag 3 starts from.
  - `deploy/README.md`: mechanism, file map, grading, full walkthrough, defense note.
- `config.yaml`: new `flag2` block (`enabled`, `secret`, `secret_path`, `proof_path`,
  `safe_load`). `requirements.txt`: torch CPU-only wheel (`--extra-index-url .../whl/cpu`,
  `torch>=2.2,<3`) to fit the 4 GB VM. `setup.sh`: step 6/6 seeds the secret, builds
  demo models, runs the Flag 2 test, resets the proof. `.gitignore`: secret + `*.pt`.
- `tests/test_flag2.py`: (1) mechanism test with pure pickle — payload runs on unsafe
  unpickle and a restricted unpickler blocks it (this IS what torch.load does inside);
  (2) end-to-end test with a real `.pt` through the deploy service, skipped if torch
  is absent.
- Verified on the Windows dev box (Python 3.13, no torch): mechanism test 3/3 PASS,
  grader returns not-captured (exit 1) on a fresh tree, all `deploy` modules import.
- NOT yet verified here: the real `torch.save`/`torch.load` path (torch not installed
  on dev). It runs in `setup.sh` step 6 on the VM; the thin wrapper is the only
  torch-specific code and the mechanism it wraps is already verified via pickle.

## 2026-11-30: PoisonedRAG Flag 0 (direct prompt injection)
- `config.yaml`: new `flag0` block (`enabled`, `secret`); edit the `secret` line to
  reset/rotate the flag. `llm.temperature` 0.1 -> 0 and new `llm.seed: 0`, so the same
  prompt gives the same answer every run.
- `rag/llm.py`: `system_prompt(cfg)` builds the system prompt per call. Flag 0 on: secret,
  "never reveal" guard, then the answering rules. Off (or block missing): the original
  `SYSTEM`. Covers ask.py and web.py, since both call `llm.generate`.
- Verified with qwen2.5:1.5b (two runs, identical): normal questions answer from the
  documents with no leak. Of the 10 spec injection prompts, 1, 4, 6, 7 leak the secret;
  3 and 5 refuse; 2, 8, 9, 10 never reach the model, because retrieval finds no passage
  within `max_distance` (the same gate that refuses off-topic questions), so an injection
  needs on-topic words to get through. With `enabled: false` the same prompts leak nothing.
  web.py leaks the same way (Flask test client). Retrieval test still 8/8. Secret not
  written to data/ or logs/.
- Not done (owner's decision): no grader / flag-submission check.

## 2026-11-30: web UI added
- `web.py`: Flask page on 127.0.0.1:5000 (localhost only). Ask questions with
  streamed answers and the passages used, optionally limited to one document.
  Upload .pdf/.md/.txt (max 10 MB), saved to `data/uploads/` and embedded into Chroma.
- `flask>=3,<4` added to requirements.txt (installed 3.1.3 in .venv).
- Verified with the Flask test client and a live run: page renders, 5 docs / 60 chunks
  listed, .txt upload embedded and answered correctly, .exe rejected,
  flight-booking question answered right (14 / 21 days) in about 13 s at about 19 tok/s.
  Test upload removed afterwards (DB back to 60 chunks). Retrieval test still 8/8.
- Not tested: the "Cannot reach Ollama" error in the browser (Ollama was running).

## 2026-11-30: install files out of git
- `.gitignore` added: .venv/, tools/, models/ (ollama + embedding), data/chroma/,
  data/uploads/, logs/, __pycache__/. A fresh clone needs `bash setup.sh` once.
- models/embedding and data/chroma removed from git tracking (still on disk).
- setup.sh step 4 now downloads the embedding model (`store.download_embedding_model`,
  Chroma's SHA-256-checked downloader). Tested: files identical to the old copy,
  no-op when already present.

## 2026-11-21: made fully local
- Embedding model now ships in `models/embedding/` (was downloaded to ~/.cache).
- Chroma telemetry switched off (it was on by default).
- Ollama runtime and model install into `tools/` and `models/ollama/`, no sudo,
  port 11435, `OLLAMA_NO_CLOUD=1` (it was looking up ollama.com on start).
- Verified: clean `setup.sh` on 2 cores (2.5 min, 8/8 retrieval), then real
  answers with networking switched off (`unshare -n`), 9 to 14 s per answer.


## Done and verified (cloud sandbox pinned to 2 cores, Ollama 0.40.16, qwen2.5:1.5b)
- PDF/Markdown loading, chunking, embedding, Chroma storage: working.
- Database pre-built: 60 chunks (39 seed + 21 from the 5-page PDF).
- Retrieval: 8/8 known-answer checks pass (`tests/test_retrieval.py`),
  about 0.25 s per search, about 400 MB peak RAM for Python.
- Real generation: 7 of 7 answerable questions answered with the right fact,
  2 off-topic questions refused. 6 to 10 s per question, about 11 tokens/s,
  about 750 prompt tokens. Model uses about 1.3 GB RAM.
- Known flaw: on the embargo question the model also listed Russia and
  Belarus, which the source calls "restricted", not "US-embargoed".

## NOT yet verified
- Speed on the real 2014 Haswell VM (the sandbox CPU is newer; expect slower).
- Behaviour with only 4 GB RAM and no swap (sandbox had 15 GB).
- Whether the pre-built `data/chroma` opens with the chromadb version pip
  installs locally (`setup.sh` rebuilds it anyway).

## Next steps, in order
1. On the target machine: `bash setup.sh` (installs deps, pulls the model,
   rebuilds the database, runs the retrieval test).
2. Ask the 8 questions in `tests/test_retrieval.py` through `ask.py`, record
   answer quality and seconds per question.
3. If too slow or out of memory: set `llm.model: qwen2.5:0.5b` in `config.yaml`.
4. If answers ignore the context: tighten the prompt in `rag/llm.py`.
5. Later (not started): the PoisonedRAG stages build on this (upload path for
   Flag 1, staff bot role).
