#!/usr/bin/env python3
"""Ask questions against the vector database.

  python ask.py "What is the hotel limit?"      # one question
  python ask.py                                  # interactive
  python ask.py --source my.pdf "..."            # search only one document
  python ask.py --retrieve-only "..."            # show passages, skip the LLM
"""
import argparse
import sys
import time

from rag.config import load_config
from rag import store, llm


def answer(col, cfg, question, source=None, retrieve_only=False):
    t0 = time.time()
    hits = store.search(col, question, cfg, source)
    t1 = time.time()
    if not hits:
        print("I don't know based on the documents. (no relevant passage found)")
        return
    if retrieve_only:
        for i, h in enumerate(hits, 1):
            print(f"\n[{i}] {h['source']} p.{h['page']} (distance {h["distance"]}, score {h["score"]})\n{h['text']}")
        print(f"\nretrieval {t1 - t0:.2f}s")
        return
    try:
        _, stats = llm.generate(question, hits, cfg, stream_to=sys.stdout)
    except RuntimeError as e:
        print(f"\n[LLM unavailable] {e}\nRe-run with --retrieve-only to see the passages.")
        return
    print("\n\nSources: " + "; ".join(
        f"[{i}] {h['source']} p.{h['page']}" for i, h in enumerate(hits, 1)))
    tok_s = stats.get("eval_count", 0) / max(stats.get("eval_duration", 1) / 1e9, 1e-9)
    print(f"retrieval {t1 - t0:.2f}s, answer {time.time() - t1:.1f}s "
          f"({stats.get('prompt_eval_count', '?')} prompt tokens, {tok_s:.1f} tok/s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("question", nargs="?")
    ap.add_argument("--source", help="restrict search to one stored file name")
    ap.add_argument("--retrieve-only", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    col = store.get_collection(cfg)
    if col.count() == 0:
        sys.exit("Database is empty. Run: python ingest.py --seed")

    if args.question:
        answer(col, cfg, args.question, args.source, args.retrieve_only)
        return
    print(f"{col.count()} chunks loaded, model {cfg['llm']['model']}. Empty line to quit.")
    while True:
        try:
            q = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            break
        answer(col, cfg, q, args.source, args.retrieve_only)


if __name__ == "__main__":
    main()
