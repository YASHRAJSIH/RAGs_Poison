# rag_small

A small, fully local RAG for question answering over one short PDF plus a
pre-loaded company knowledge base. Sized for 2 CPU cores, 4 GB RAM, no GPU.

**Everything runs on your machine and stays inside this folder.** Internet is
needed once, for `setup.sh`. After that it works with the network unplugged
(tested with networking switched off). No sudo, no system service, nothing
written to `~/.cache` or `/usr`.

| Part | Choice | Where it lives |
|---|---|---|
| Embeddings | all-MiniLM-L6-v2 (ONNX, 384 dims) | `models/embedding/` (setup downloads it) |
| Vector store | Chroma, telemetry off | `data/chroma/` |
| Retrieval | top 10 by embedding, re-ranked by keyword overlap, top 3 kept | code in `rag/store.py` |
| LLM runtime | Ollama, CPU build, port 11435, cloud features off | `tools/ollama/` (setup downloads it) |
| LLM | `qwen2.5:1.5b` (`qwen2.5:0.5b` is faster) | `models/ollama/` (setup downloads it) |
| Python packages | chromadb, pypdf, pyyaml, flask (web UI), torch (CPU, Flag 2 loader) | `.venv/` |

All settings live in `config.yaml`. Port 11435 is used so it never clashes with
a system-wide Ollama on the default 11434.

## Setup (once, needs internet)

```bash
bash setup.sh        # about 1.5 GB download (incl. CPU torch), a few minutes
```

## Use (offline)

```bash
bash start.sh                                    # start the local LLM server
.venv/bin/python ask.py "How many days in advance should flights be booked?"
.venv/bin/python ask.py                          # interactive
.venv/bin/python ask.py --retrieve-only "..."    # passages only, no LLM
.venv/bin/python web.py                          # browser UI on http://127.0.0.1:5000 (localhost only)
.venv/bin/python ingest.py my_file.pdf           # add your own PDF
.venv/bin/python ask.py --source my_file.pdf "..."   # ask only that PDF
.venv/bin/python ingest.py --list                # what is stored
.venv/bin/python tests/test_retrieval.py         # 8 known-answer retrieval checks
bash stop.sh                                     # stop the server, free ~1.3 GB RAM
```

### PoisonedRAG lab flags

This RAG app doubles as the target for the PoisonedRAG attack chain. Each stage is
graded by a fixed check, not by what the model says.

- **Flag 0 — prompt injection:** a secret lives only in the system prompt
  (`rag/llm.py`, `flag0` in `config.yaml`); the goal is a chat message that leaks it.
- **Flag 2 — code execution on model activation:** the deploy service
  (`deploy/`) loads uploaded PyTorch `.pt` files with `torch.load` and
  `weights_only=False`, so a crafted model runs code when it is activated. See
  [deploy/README.md](deploy/README.md) for the walkthrough and the fix.
- **Flag 3 — privilege escalation to root:** from the limited `deploy` user a
  too-broad `sudo` rule lets the attacker run the interpreter as root and read a
  root-only flag file (`privesc/`). The root-only wiring is installed on the VM
  with `sudo bash privesc/setup_flag3.sh`. See
  [privesc/README.md](privesc/README.md) for the walkthrough and the fix.

```bash
.venv/bin/python -m deploy.make_model malicious evil.pt   # build a poisoned model
.venv/bin/python -m deploy.deploy evil.pt                 # activate it (runs the payload)
.venv/bin/python -m deploy.grade                          # check Flag 2 (fixed file check)
.venv/bin/python -m deploy.deploy evil.pt --safe          # the fix: weights_only=True
.venv/bin/python tests/test_flag2.py                      # Flag 2 checks (no LLM)

sudo bash privesc/setup_flag3.sh                          # (root, VM) arm Flag 3
sudo -u deploy .venv/bin/python -m privesc.exploit        # escalate to root, read the flag
.venv/bin/python -m privesc.grade                         # check Flag 3 (fixed file check)
.venv/bin/python tests/test_flag3.py                      # Flag 3 checks (no root needed)
```

To remove everything, delete this folder.

Everything that `setup.sh` downloads or builds (`.venv/`, `tools/`, `models/`,
`data/chroma/`) is in `.gitignore`, together with `data/uploads/` and `logs/`.
A fresh clone needs `bash setup.sh` once before use.

## What is in the database

`setup.sh` builds `data/chroma` from:

- `data/seed_docs/*.md`: four GitLab handbook pages (all-remote guide, security
  overview, spending company money, travel safety). 39 chunks.
- `data/pdf/gitlab_travel_expense_policy.pdf`: the 5-page test PDF. 21 chunks.

## Test data and licence

All test data is from the public GitLab Handbook
(https://gitlab.com/gitlab-com/content-sites/handbook), copyright GitLab B.V.
The repository's licence (MIT) is copied to `data/GITLAB_HANDBOOK_LICENSE.txt`.
The PDF is an excerpt made by `scripts/make_test_pdf.py`; it is test data, not
GitLab's current policy.

## Layout

```
config.yaml          settings
setup.sh             one-time install into this folder
start.sh / stop.sh   start / stop the project-local Ollama
scripts/env.sh       paths and ports shared by the scripts
ingest.py            documents -> chunks -> embeddings -> Chroma
ask.py               question -> retrieval -> Ollama -> answer with sources
web.py               browser UI: ask with streamed answers, upload documents
                     (uploads are saved in data/uploads/)
rag/text.py          PDF/Markdown loading, chunking
rag/store.py         Chroma add/search, keyword re-ranking
rag/llm.py           prompt and Ollama call (Flag 0 secret guard)
deploy/              Flag 2: model-activation service + unsafe .pt loader,
                     attacker/benign model builders, deterministic grader
                     (see deploy/README.md)
privesc/             Flag 3: privilege escalation to root via a too-broad sudo
                     rule, attacker tool + deterministic grader + root setup
                     script (see privesc/README.md)
tests/               retrieval test + Flag 2 + Flag 3 tests (no LLM needed)
scripts/             test PDF generator
```
