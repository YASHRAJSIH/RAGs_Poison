# Where the work stopped (2026-11-30)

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
