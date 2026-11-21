"""Loading documents (PDF, Markdown, text) and splitting them into chunks."""
import re
from pathlib import Path


def clean_markdown(text):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)        # front matter
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)               # comments
    text = re.sub(r"\{\{[%<].*?[%>]\}\}", " ", text, flags=re.S)      # Hugo shortcodes
    text = re.sub(r"<[^>\n]+>", " ", text)                            # HTML tags
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)                 # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)              # links -> label
    text = re.sub(r"[*_`]{1,3}", "", text)                            # emphasis marks
    text = re.sub(r"^\s*#+\s*", "", text, flags=re.M)                 # heading marks
    text = re.sub(r"^\s*[-|: ]{3,}\s*$", "", text, flags=re.M)        # table rules
    return text


def load_pages(path):
    """Return a list of (page_number, text). Non-PDF files are one 'page'."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".md", ".markdown"):
        text = clean_markdown(text)
    return [(1, text)]


def chunk_pages(pages, chunk_words=170, overlap_words=25):
    """Split into overlapping word windows. Each chunk remembers its first page."""
    words = []                                   # (word, page)
    for page_no, text in pages:
        words.extend((w, page_no) for w in text.split())
    chunks, step = [], max(1, chunk_words - overlap_words)
    for start in range(0, len(words), step):
        window = words[start:start + chunk_words]
        if len(window) < 20 and chunks:          # tiny tail: already in the overlap
            break
        chunks.append({"text": " ".join(w for w, _ in window), "page": window[0][1]})
        if start + chunk_words >= len(words):
            break
    return chunks
