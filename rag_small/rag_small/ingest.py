#!/usr/bin/env python3
"""Put documents into the vector database.

  python ingest.py --seed              # load the bundled company docs (data/seed_docs)
  python ingest.py path/to/file.pdf    # add your own PDF / .md / .txt
  python ingest.py --reset --seed      # wipe the database and rebuild it
  python ingest.py --list              # show what is stored
"""
import argparse
import time
from collections import Counter
from pathlib import Path

from rag.config import ROOT, load_config
from rag import store


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    cfg = load_config()

    if args.reset:
        store.reset(cfg)
        print("Database wiped.")
    col = store.get_collection(cfg)

    files = [Path(f) for f in args.files]
    if args.seed:
        files += sorted((ROOT / "data" / "seed_docs").glob("*.md"))
    for f in files:
        t = time.time()
        n = store.add_document(col, f, cfg)
        print(f"{f.name}: {n} chunks in {time.time() - t:.1f}s")

    if args.list or not files:
        counts = Counter(m["source"] for m in col.get(include=["metadatas"])["metadatas"])
        print(f"\n{col.count()} chunks stored:")
        for name, n in sorted(counts.items()):
            print(f"  {n:4d}  {name}")


if __name__ == "__main__":
    main()
