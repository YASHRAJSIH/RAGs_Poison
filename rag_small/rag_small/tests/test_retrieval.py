#!/usr/bin/env python3
"""Retrieval check that needs no LLM: is the fact in the top-k passages?

  python tests/test_retrieval.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag.config import load_config  # noqa: E402
from rag import store  # noqa: E402

PDF = "gitlab_travel_expense_policy.pdf"
CASES = [  # (question, expected source, text that must appear in a retrieved passage)
    ("Up to what amount can a single item be expensed via Navan?", PDF, "$5,000"),
    ("After how many days will an expense claim no longer be reimbursed?", PDF, "90 days"),
    ("How many days in advance should flights be booked?", PDF, "14 days"),
    ("What is the equipment budget for new hires?", PDF, "1,500"),
    ("Above what amount do US team members need to submit receipts?", PDF, "$50"),
    ("Which countries are US-embargoed for company devices?",
     "travel_safety_and_security.md", "North Korea"),
    ("How do I report a security incident?", "security_overview.md", "incident"),
    ("What is the recipe for chocolate cake?", None, None),   # must find nothing
]


def main():
    cfg = load_config()
    col = store.get_collection(cfg)
    failed = 0
    for question, source, needle in CASES:
        hits = store.search(col, question, cfg)
        if source is None:
            ok = not hits
        else:
            ok = any(h["source"] == source and needle.lower() in h["text"].lower() for h in hits)
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {question}")
    print(f"\n{len(CASES) - failed}/{len(CASES)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
