#!/usr/bin/env python3
"""Simple local web UI for the RAG. One file, uses the existing rag/ package.

  .venv/bin/pip install flask        # once
  bash start.sh                      # start the local LLM server
  .venv/bin/python web.py            # then open http://127.0.0.1:5000

Listens on 127.0.0.1 only, so nobody else on the network can reach it.
"""
import json
import queue
import threading
import time
from collections import Counter
from pathlib import Path

from flask import Flask, Response, jsonify, request
from werkzeug.utils import secure_filename

from rag import llm, store
from rag.config import ROOT, load_config

UPLOAD_DIR = ROOT / "data" / "uploads"
ALLOWED = {".pdf", ".md", ".txt"}

cfg = load_config()
col = store.get_collection(cfg)
ingest_lock = threading.Lock()          # one upload at a time

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024   # 10 MB per upload


def documents():
    metas = col.get(include=["metadatas"])["metadatas"]
    return sorted(Counter(m["source"] for m in metas).items())


@app.get("/")
def index():
    return PAGE.replace("{{MODEL}}", cfg["llm"]["model"])


@app.get("/api/docs")
def api_docs():
    return jsonify([{"name": n, "chunks": c} for n, c in documents()])


@app.post("/api/upload")
def api_upload():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="No file chosen."), 400
    name = secure_filename(f.filename)
    if Path(name).suffix.lower() not in ALLOWED:
        return jsonify(error="Only .pdf, .md and .txt files are allowed."), 400
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / name
    f.save(path)
    try:
        with ingest_lock:
            t = time.time()
            n = store.add_document(col, path, cfg)
    except Exception as e:                      # e.g. scanned PDF with no text
        path.unlink(missing_ok=True)
        return jsonify(error=str(e)), 400
    return jsonify(name=name, chunks=n, seconds=round(time.time() - t, 1))


@app.post("/api/ask")
def api_ask():
    """Streams newline-delimited JSON: one 'sources' line, then 'token' lines, then 'done'."""
    data = request.get_json(force=True)
    question = (data.get("question") or "").strip()
    source = data.get("source") or None
    if not question:
        return jsonify(error="Empty question."), 400

    t0 = time.time()
    hits = store.search(col, question, cfg, source)
    t_retrieval = time.time() - t0

    def events():
        yield json.dumps({"type": "sources", "retrieval_sec": round(t_retrieval, 2),
                          "hits": hits}) + "\n"
        if not hits:
            yield json.dumps({"type": "token",
                              "text": "I don't know based on the documents."}) + "\n"
            yield json.dumps({"type": "done"}) + "\n"
            return

        # llm.generate writes tokens to a file-like object; bridge it to this generator.
        q = queue.Queue()

        class Sink:
            def write(self, s):
                q.put(("token", s))

            def flush(self):
                pass

        def worker():
            try:
                _, stats = llm.generate(question, hits, cfg, stream_to=Sink())
                q.put(("done", stats))
            except Exception as e:
                q.put(("error", str(e)))

        t1 = time.time()
        threading.Thread(target=worker, daemon=True).start()
        while True:
            kind, val = q.get()
            if kind == "token":
                yield json.dumps({"type": "token", "text": val}) + "\n"
            elif kind == "error":
                yield json.dumps({"type": "error", "text": val}) + "\n"
                return
            else:
                tok = val.get("eval_count", 0)
                sec = max(val.get("eval_duration", 1) / 1e9, 1e-9)
                yield json.dumps({"type": "done", "answer_sec": round(time.time() - t1, 1),
                                  "tok_per_sec": round(tok / sec, 1)}) + "\n"
                return

    return Response(events(), mimetype="application/x-ndjson",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local RAG</title>
<style>
  :root { --bg:#f6f7f9; --card:#fff; --text:#1d2330; --muted:#667085; --line:#e3e6ea;
          --accent:#2f6fde; --accent-text:#fff; --err:#c4320a; --code:#f1f3f6; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#14171c; --card:#1d2128; --text:#e6e8eb; --muted:#9aa3af; --line:#2d333c;
            --accent:#5b8ff0; --accent-text:#0d1117; --err:#ff8a65; --code:#262b33; } }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--text);
         font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
  main { max-width:860px; margin:0 auto; padding:24px 16px 48px; }
  h1 { font-size:20px; margin:0 0 2px; }
  .sub { color:var(--muted); font-size:13px; margin-bottom:20px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px;
          padding:16px; margin-bottom:16px; }
  .row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
  textarea { width:100%; min-height:70px; resize:vertical; padding:10px; border-radius:8px;
             border:1px solid var(--line); background:var(--bg); color:var(--text); font:inherit; }
  select, input[type=file] { font:inherit; color:var(--text); }
  select { padding:7px; border-radius:8px; border:1px solid var(--line); background:var(--bg); }
  button { font:inherit; padding:8px 16px; border:0; border-radius:8px; cursor:pointer;
           background:var(--accent); color:var(--accent-text); font-weight:600; }
  button:disabled { opacity:.5; cursor:wait; }
  #answer { white-space:pre-wrap; min-height:24px; }
  .muted { color:var(--muted); font-size:13px; }
  .err { color:var(--err); }
  details { border-top:1px solid var(--line); padding:8px 0; }
  details:first-of-type { border-top:0; }
  summary { cursor:pointer; font-size:14px; }
  .passage { background:var(--code); padding:10px; border-radius:6px; font-size:13px;
             margin-top:6px; white-space:pre-wrap; }
  ul { margin:6px 0 0; padding-left:18px; }
  .label { font-weight:600; font-size:13px; text-transform:uppercase; letter-spacing:.04em;
           color:var(--muted); margin-bottom:8px; }
</style>
</head>
<body>
<main>
  <h1>Local RAG</h1>
  <div class="sub">Model {{MODEL}} running on this machine. Nothing leaves your computer.</div>

  <div class="card">
    <div class="label">Ask</div>
    <textarea id="q" placeholder="e.g. How many days in advance should flights be booked?"></textarea>
    <div class="row" style="margin-top:8px">
      <select id="source"><option value="">All documents</option></select>
      <button id="askBtn">Ask</button>
      <span class="muted">Ctrl+Enter to send</span>
    </div>
  </div>

  <div class="card" id="answerCard" hidden>
    <div class="label">Answer</div>
    <div id="answer"></div>
    <div id="stats" class="muted" style="margin-top:8px"></div>
  </div>

  <div class="card" id="sourcesCard" hidden>
    <div class="label">Passages used</div>
    <div id="sources"></div>
  </div>

  <div class="card">
    <div class="label">Documents in the database</div>
    <div class="row">
      <input type="file" id="file" accept=".pdf,.md,.txt">
      <button id="upBtn">Add document</button>
      <span id="upMsg" class="muted"></span>
    </div>
    <ul id="docs"></ul>
  </div>
</main>
<script>
const $ = id => document.getElementById(id);
const esc = s => s.replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

async function loadDocs() {
  const docs = await (await fetch("/api/docs")).json();
  $("docs").innerHTML = docs.map(d => `<li>${esc(d.name)} <span class="muted">(${d.chunks} chunks)</span></li>`).join("");
  const sel = $("source"), cur = sel.value;
  sel.innerHTML = '<option value="">All documents</option>' +
    docs.map(d => `<option value="${esc(d.name)}">${esc(d.name)}</option>`).join("");
  sel.value = cur;
}

async function ask() {
  const question = $("q").value.trim();
  if (!question) return;
  $("askBtn").disabled = true;
  $("answerCard").hidden = false;
  $("answer").textContent = "";
  $("answer").className = "";
  $("stats").textContent = "Searching...";
  $("sourcesCard").hidden = true;
  let retrieval = 0, started = Date.now(), first = true;
  try {
    const res = await fetch("/api/ask", {method: "POST", headers: {"Content-Type": "application/json"},
                                         body: JSON.stringify({question, source: $("source").value})});
    if (!res.ok) throw new Error((await res.json()).error);
    const reader = res.body.getReader(), dec = new TextDecoder();
    let buf = "";
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      buf += dec.decode(value, {stream: true});
      let i;
      while ((i = buf.indexOf("\n")) >= 0) {
        const ev = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1);
        if (ev.type === "sources") {
          retrieval = ev.retrieval_sec;
          $("stats").textContent = ev.hits.length ? "Thinking... (a small CPU model can take 10 to 60 s)" : "";
          if (ev.hits.length) {
            $("sourcesCard").hidden = false;
            $("sources").innerHTML = ev.hits.map((h, n) =>
              `<details><summary>[${n + 1}] ${esc(h.source)}, page ${h.page}
                 <span class="muted">(distance ${h.distance})</span></summary>
                 <div class="passage">${esc(h.text)}</div></details>`).join("");
          }
        } else if (ev.type === "token") {
          if (first) { $("stats").textContent = "Writing..."; first = false; }
          $("answer").textContent += ev.text;
        } else if (ev.type === "error") {
          $("answer").className = "err";
          $("answer").textContent = ev.text;
          $("stats").textContent = "";
        } else if (ev.type === "done") {
          $("stats").textContent = ev.answer_sec !== undefined
            ? `Search ${retrieval}s, answer ${ev.answer_sec}s, ${ev.tok_per_sec} tokens/s`
            : `No relevant passage found (search ${retrieval}s)`;
        }
      }
    }
  } catch (e) {
    $("answer").className = "err";
    $("answer").textContent = e.message;
    $("stats").textContent = "";
  }
  $("askBtn").disabled = false;
}

async function upload() {
  const f = $("file").files[0];
  if (!f) { $("upMsg").textContent = "Choose a file first."; return; }
  $("upBtn").disabled = true;
  $("upMsg").className = "muted";
  $("upMsg").textContent = "Reading and embedding...";
  const fd = new FormData(); fd.append("file", f);
  try {
    const res = await fetch("/api/upload", {method: "POST", body: fd});
    const out = await res.json();
    if (!res.ok) throw new Error(out.error || "Upload failed");
    $("upMsg").textContent = `Added ${out.name}: ${out.chunks} chunks in ${out.seconds}s`;
    $("file").value = "";
    await loadDocs();
  } catch (e) {
    $("upMsg").className = "err";
    $("upMsg").textContent = e.message === "Failed to fetch" ? "Upload failed (file over 10 MB?)" : e.message;
  }
  $("upBtn").disabled = false;
}

$("askBtn").onclick = ask;
$("upBtn").onclick = upload;
$("q").addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) ask(); });
loadDocs();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    print(f"Open http://127.0.0.1:5000  (model {cfg['llm']['model']}, {col.count()} chunks)")
    app.run(host="127.0.0.1", port=5000, threaded=True)
