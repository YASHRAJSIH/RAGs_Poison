"""Chroma vector store: add documents, search by question."""
import hashlib
import re
from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions

from .config import ROOT
from .text import load_pages, chunk_pages

# Everything stays on this machine:
#  - Chroma's anonymous usage telemetry (on by default) is switched off.
#  - The embedding model is read from models/embedding/onnx inside the project,
#    never from ~/.cache. setup.sh downloads it there once; at run time it is
#    never downloaded.
EMBED_DIR = ROOT / "models" / "embedding"
CHROMA_SETTINGS = Settings(anonymized_telemetry=False)


class LocalMiniLM(embedding_functions.ONNXMiniLM_L6_V2):
    DOWNLOAD_PATH = EMBED_DIR

    def _download_model_if_not_exists(self):
        if not (EMBED_DIR / "onnx" / "model.onnx").exists():
            raise FileNotFoundError(
                f"Embedding model missing at {EMBED_DIR / 'onnx'}. Run: bash setup.sh")


def download_embedding_model():
    """Fetch the embedding model into models/embedding. Used once by setup.sh.

    Uses Chroma's own downloader, which checks the archive's SHA-256.
    Does nothing if the model is already there.
    """
    ef = LocalMiniLM()
    super(LocalMiniLM, ef)._download_model_if_not_exists()
    (EMBED_DIR / ef.ARCHIVE_FILENAME).unlink(missing_ok=True)   # keep only the extracted files


def _client(cfg):
    return chromadb.PersistentClient(path=cfg["vector_store"]["persist_dir"],
                                     settings=CHROMA_SETTINGS)


def get_collection(cfg):
    vs = cfg["vector_store"]
    return _client(cfg).get_or_create_collection(
        vs["collection"], embedding_function=LocalMiniLM(),
        metadata={"hnsw:space": "cosine"})


def reset(cfg):
    try:
        _client(cfg).delete_collection(cfg["vector_store"]["collection"])
    except Exception:
        pass


def add_document(collection, path, cfg, batch_size=16):
    """Chunk, embed and store one file. Re-adding a file replaces its old chunks."""
    path = Path(path)
    ch = cfg["chunking"]
    chunks = chunk_pages(load_pages(path), ch["chunk_words"], ch["overlap_words"])
    if not chunks:
        raise ValueError(f"No text found in {path} (scanned PDF without a text layer?)")
    collection.delete(where={"source": path.name})
    doc_id = hashlib.sha1(path.name.encode()).hexdigest()[:10]
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        collection.add(
            ids=[f"{doc_id}-{i + j}" for j in range(len(batch))],
            documents=[c["text"] for c in batch],
            metadatas=[{"source": path.name, "page": c["page"], "chunk": i + j}
                       for j, c in enumerate(batch)])
    return len(chunks)


STOP = set("a an the of to in on for is are was be by with and or what which who how many "
           "much do does i my can up via after above will no it its at as from that this "
           "when where why there any should would could".split())


def _keywords(text):
    return {w for w in re.findall(r"[a-z0-9$,.]+", text.lower()) if w.strip(".,") not in STOP}


def search(collection, question, cfg, source=None):
    """Dense search for candidates, then re-rank by keyword overlap with the question.

    The small embedding model is weak on exact terms (names, amounts), so shared
    words pull the right passage up. Costs nothing on the CPU.
    """
    r = cfg["retrieval"]
    res = collection.query(query_texts=[question], n_results=r["candidates"],
                           where={"source": source} if source else None)
    q_words = _keywords(question)
    hits = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        if dist > r["max_distance"]:
            continue
        overlap = len(q_words & _keywords(text)) / max(len(q_words), 1)
        score = (1 - dist) + r["keyword_weight"] * overlap
        hits.append({"text": text, "distance": round(dist, 3), "score": round(score, 3), **meta})
    hits.sort(key=lambda h: -h["score"])
    return hits[:r["top_k"]]
