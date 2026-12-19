"""Source-aware chunks, BM25, cosine similarity and reciprocal rank fusion."""
from dataclasses import replace
from functools import lru_cache
import re
import numpy as np
from rank_bm25 import BM25Okapi

from ..config import settings
from ..ingestion.parser import digest


def tokenize(text):
    stop = {"what", "is", "the", "a", "an", "of", "in", "across", "which", "are", "for", "to", "and", "does", "show", "exact", "supporting", "your", "answer", "information", "documents"}
    return [t for t in re.findall(r"\w+", text.lower()) if t not in stop]


def searchable(evidence):
    return (evidence.context + " " if evidence.context else "") + evidence.text


def rewrite_query(query):
    # Expand common financial synonyms without removing original source terms.
    normalized = " ".join(query.split())
    terms = set(tokenize(normalized))
    expansions = {"turnover": "revenue", "revenue": "turnover",
                  "yearly": "annual", "quarterly": "quarter"}
    return normalized + "".join(" " + value for key, value in expansions.items() if key in terms)


def chunk_evidence(evidence, size=None, overlap=None):
    size = settings.chunk_size if size is None else size
    overlap = settings.overlap if overlap is None else overlap
    if not 0 <= overlap < size:
        raise ValueError("Invalid chunk settings")
    result = []
    for item in evidence:
        if len(item.text) <= size:
            result.append(item)
            continue
        for start in range(0, len(item.text), size - overlap):
            part = item.text[start:start + size]
            result.append(replace(item, text=part, evidence_id=digest(f"{item.evidence_id}:{start}".encode())))
            if start + size >= len(item.text):
                break
    return result


def rrf(rankings, constant=60):
    scores = {}
    for ranking in rankings:
        for rank, idx in enumerate(dict.fromkeys(ranking), 1):
            scores[idx] = scores.get(idx, 0.0) + 1 / (constant + rank)
    return sorted(scores, key=lambda i: (-scores[i], i))


def embed(text, model, task):
    from google import genai
    from google.genai import types
    client = genai.Client(http_options=types.HttpOptions(timeout=12000, retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        response = client.models.embed_content(model=model, contents=text,
                    config=types.EmbedContentConfig(task_type=task))
        return tuple(response.embeddings[0].values)
    finally:
        client.close()


class Index:
    def __init__(self, documents, embedder=embed):
        self.items = chunk_evidence([e for d in documents for e in d.evidence])
        self._default_embedder = embedder is embed
        self.embedder = lru_cache(maxsize=2048)(embedder)
        self.vectors = None
        self.mode = "keyword-only"
        self.bm25 = BM25Okapi([tokenize(searchable(e)) or [""] for e in self.items]) if self.items else None

    def enable_vectors(self):
        if not self.items:
            return
        try:
            if self._default_embedder:
                from google import genai
                from google.genai import types
                client = genai.Client(http_options=types.HttpOptions(timeout=12000,
                                      retry_options=types.HttpRetryOptions(attempts=1)))
                try:
                    values = []
                    for start in range(0, len(self.items), 32):
                        batch = [searchable(e) for e in self.items[start:start + 32]]
                        response = client.models.embed_content(model=settings.embedding_model, contents=batch,
                                   config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"))
                        values.extend(v.values for v in response.embeddings)
                finally:
                    client.close()
            else:
                values = [self.embedder(searchable(e), settings.embedding_model, "RETRIEVAL_DOCUMENT")
                          for e in self.items]
            vectors = np.asarray(values, dtype=np.float32)
            if len(vectors) != len(self.items):
                raise ValueError("Embedding count mismatch")
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            if not np.all(norms > 0) or not np.isfinite(vectors).all():
                raise ValueError("Invalid embeddings")
            self.vectors = vectors / norms
            self.mode = "hybrid"
        except Exception:
            self.vectors = None
            self.mode = "keyword-only"

    def search(self, query, k=None, document_ids=None):
        if not self.items or not tokenize(query):
            return []
        query = rewrite_query(query)
        allowed = [i for i, e in enumerate(self.items) if document_ids is None or e.document_id in document_ids]
        scores = self.bm25.get_scores(tokenize(query))
        # BM25 may be negative for common terms. Require at least one matching token.
        terms = set(tokenize(query))
        lexical = sorted((i for i in allowed if terms.intersection(tokenize(searchable(self.items[i])))),
                         key=lambda i: (-scores[i], i))
        rankings = [lexical]
        if self.vectors is not None:
            try:
                q = np.asarray(self.embedder(query, settings.embedding_model, "RETRIEVAL_QUERY"), dtype=np.float32)
                norm = np.linalg.norm(q)
                if not norm or not np.isfinite(q).all():
                    raise ValueError("Invalid query embedding")
                similarities = self.vectors @ (q / norm)
                semantic = [i for i in allowed if similarities[i] >= 0.45]
                rankings.append(sorted(semantic, key=lambda i: (-similarities[i], i)))
            except Exception:
                self.mode = "keyword-only"
                self.vectors = None
        order = rrf(rankings) if len(rankings) > 1 else lexical
        return [self.items[i] for i in order[:k or settings.top_k]]
