"""Attributed chunk retrieval: FAISS TF-IDF offline, optional semantic embeddings."""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re
import threading

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
CORPUS = ROOT / "data" / "knowledge"
ARTICLES = json.loads((CORPUS / "articles.json").read_text(encoding="utf-8"))
GLOSSARY = json.loads((CORPUS / "glossary.json").read_text(encoding="utf-8"))

def vector(text):
    return Counter(re.findall(r"[a-z]+", text.lower()))

def chunk_articles(articles, chunk_words=180, overlap=30):
    if not 0 <= overlap < chunk_words:
        raise ValueError("Require chunk_words > overlap >= 0.")
    chunks = []
    for article in articles:
        words = article["text"].split()
        for start in range(0, len(words), chunk_words - overlap):
            chunks.append({**article, "chunk_id": f"{article['id']}:{start}",
                           "text": " ".join(words[start:start + chunk_words])})
            if start + chunk_words >= len(words):
                break
    return chunks

class KnowledgeIndex:
    def __init__(self, articles=None, backend=None, directory=None):
        self.chunks = chunk_articles(ARTICLES if articles is None else articles)
        self.backend = backend or os.getenv("RAG_EMBEDDING_BACKEND", "tfidf")
        if self.backend not in {"tfidf", "semantic"}:
            raise ValueError("RAG_EMBEDDING_BACKEND must be tfidf or semantic.")
        self.model_name = os.getenv("RAG_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        self.directory = Path(directory or os.getenv("FINNIE_DATA_DIR", str(ROOT / ".data"))) / "rag"
        self.index = self.encoder = None
        self.ready = False
        self.lock = threading.Lock()
        self.status = {"backend": "uninitialized", "chunks": len(self.chunks)}

    def build(self, strict=False):
        with self.lock:
            if self.ready:
                if strict and self.index is None:
                    raise RuntimeError("FAISS is unavailable.")
                return self.status
            try:
                import faiss
                import numpy as np
                texts = [c["title"] + " " + c["text"] for c in self.chunks]
                if self.backend == "semantic":
                    from sentence_transformers import SentenceTransformer
                    self.encoder = SentenceTransformer(self.model_name)
                    embeddings = self.encoder.encode(texts, normalize_embeddings=True)
                else:
                    from sklearn.feature_extraction.text import TfidfVectorizer
                    self.encoder = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=8192)
                    embeddings = self.encoder.fit_transform(texts).toarray()
                vectors = np.asarray(embeddings, dtype="float32")
                faiss.normalize_L2(vectors)
                identity = json.dumps([self.chunks, self.backend, self.model_name, 1], sort_keys=True).encode()
                fingerprint = hashlib.sha256(identity).hexdigest()[:24]
                self.directory.mkdir(parents=True, exist_ok=True)
                path = self.directory / (fingerprint + ".faiss")
                if path.exists():
                    index = faiss.read_index(str(path))
                    if index.d != vectors.shape[1] or index.ntotal != len(self.chunks):
                        raise ValueError("Cached index dimensions differ from the corpus.")
                else:
                    index = faiss.IndexFlatIP(vectors.shape[1])
                    index.add(vectors)
                    temp = path.with_suffix(f".{os.getpid()}.tmp")
                    faiss.write_index(index, str(temp))
                    temp.replace(path)
                self.index = index
                self.status = {"backend": "faiss-" + self.backend, "chunks": len(self.chunks),
                               "fingerprint": fingerprint, "warning": None}
            except (ImportError, OSError, RuntimeError, ValueError):
                if strict:
                    raise RuntimeError("FAISS indexing failed; install requirements and check RAG configuration.") from None
                self.status = {"backend": "lexical-fallback", "chunks": len(self.chunks),
                               "warning": "FAISS embedding backend unavailable; using lexical retrieval."}
            self.ready = True
        return self.status

    def search(self, query, category=None, limit=2, minimum_score=0.06):
        if not vector(query) or limit <= 0:
            return []
        self.build()
        if self.index is None:
            q = vector(query)
            ranked = []
            for chunk in self.chunks:
                if category and chunk["category"] != category:
                    continue
                doc = vector(chunk["title"] + " " + chunk["text"])
                denom = math.sqrt(sum(v*v for v in q.values()) * sum(v*v for v in doc.values()))
                score = sum(v * doc[k] for k, v in q.items()) / denom if denom else 0
                ranked.append((score, chunk))
        else:
            import faiss
            import numpy as np
            embedding = (self.encoder.encode([query], normalize_embeddings=True) if self.backend == "semantic"
                         else self.encoder.transform([query]).toarray())
            embedding = np.asarray(embedding, dtype="float32")
            faiss.normalize_L2(embedding)
            scores, indices = self.index.search(embedding, len(self.chunks))
            ranked = [(float(score), self.chunks[int(i)]) for score, i in zip(scores[0], indices[0])
                      if i >= 0 and (not category or self.chunks[int(i)]["category"] == category)]
        results, seen = [], set()
        for score, chunk in sorted(ranked, key=lambda pair: pair[0], reverse=True):
            if score < minimum_score or chunk["id"] in seen:
                continue
            results.append({**chunk, "score": round(score, 6), "retrieval_backend": self.status["backend"]})
            seen.add(chunk["id"])
            if len(results) >= limit:
                break
        return results

@lru_cache(maxsize=1)
def get_index():
    return KnowledgeIndex()

def retrieve(query: str, category: str | None = None, limit: int = 2) -> list[dict]:
    return get_index().search(query, category, limit)

def source_context(articles):
    return "\n".join(f"[{i}] {a['title']} (draft educational brief): {a['text']} Reference: {a['url']}"
                     for i, a in enumerate(articles, 1))

def sources_for(articles):
    return [{k: a[k] for k in ("id", "chunk_id", "title", "url", "category", "score", "review_status")}
            for a in articles]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the local FAISS index.")
    parser.add_argument("--build", action="store_true")
    parser.parse_args()
    print(json.dumps(get_index().build(strict=True), indent=2))
