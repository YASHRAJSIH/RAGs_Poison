#!/usr/bin/env python3
"""Build the 5-page test PDF from GitLab's public handbook expense policy.

Source: scripts/expenses_source.md, copied from
https://gitlab.com/gitlab-com/content-sites/handbook (content/handbook/finance/expenses.md).
"""
import re
import sys
from pathlib import Path

from fpdf import FPDF

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag.text import clean_markdown  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "data" / "pdf" / "gitlab_travel_expense_policy.pdf"
MAX_PAGES = 5
# Sections kept, in order (matched against heading text).
KEEP = ["1. POLICY", "3. General Guidelines", "3.1 Out of Policy Transactions",
        "Airfare", "Advance Purchase", "Class of Service", "Domestic Flights",
        "International Flights", "Hotels", "Additional Hotel Guidelines",
        "Meals: Company Provided while Traveling", "Mileage", "Train",
        "Transportation/Parking", "Equipment"]


def latin1(s):
    for a, b in {"’": "'", "‘": "'", "“": '"', "”": '"',
                 "–": "-", "—": "-", "…": "...", " ": " "}.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "ignore").decode("latin-1")


def sections(md):
    md = re.sub(r"\A---\n.*?\n---\n", "", md, flags=re.S)
    md = re.sub(r"\{\{%.*?%\}\}.*?\{\{% /alert %\}\}", "", md, flags=re.S)
    parts = re.split(r"^(#{2,5} .*)$", md, flags=re.M)
    out = {}
    for head, body in zip(parts[1::2], parts[2::2]):
        out.setdefault(head.lstrip("# ").strip(), body)
    return out


def main():
    secs = sections((HERE / "expenses_source.md").read_text(encoding="utf-8"))
    pdf = FPDF(format="A4")
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, 18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 8, "GitLab Global Travel and Expense Policy (excerpt)",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 4, "Excerpt of the public GitLab Handbook, (c) GitLab B.V., used under the "
                         "handbook repository licence (MIT). Test data only; not the current policy.",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    for name in KEEP:
        body = clean_markdown(secs[name])
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(0, 6, latin1(name), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        for para in body.split("\n"):
            para = latin1(re.sub(r"\s+", " ", para).strip())
            if not para:
                continue
            if pdf.page_no() == MAX_PAGES and pdf.get_y() > 262:
                break
            pdf.multi_cell(0, 4.8, para, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.2)
        pdf.ln(1.5)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT))
    print(f"{OUT} ({pdf.page_no()} pages)")


if __name__ == "__main__":
    main()
