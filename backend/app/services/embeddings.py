"""Optional multilingual embeddings through an OpenAI-compatible API.

The configured embedding model must support English, Amharic and Afaan Oromo.
No external embedding service is called unless AI_EMBEDDING_MODEL is configured.
"""
import os
from functools import lru_cache
from typing import List, Optional, Sequence
import httpx


def is_configured() -> bool:
    return all(os.getenv(key, "").strip() for key in
               ("AI_BASE_URL", "AI_API_KEY", "AI_EMBEDDING_MODEL"))


def _embed(texts: Sequence[str]) -> Optional[List[List[float]]]:
    if not is_configured() or not texts:
        return None
    base_url = os.environ["AI_BASE_URL"].strip().rstrip("/")
    if not base_url.startswith(("https://", "http://")):
        return None
    try:
        response = httpx.post(
            base_url + "/embeddings",
            headers={"Authorization": f"Bearer {os.environ['AI_API_KEY']}",
                     "Content-Type": "application/json"},
            json={"model": os.environ["AI_EMBEDDING_MODEL"], "input": list(texts)},
            timeout=min(max(float(os.getenv("AI_TIMEOUT_SECONDS", "12")), 2.0), 30.0),
        )
        response.raise_for_status()
        data = response.json()["data"]
        ordered = sorted(data, key=lambda item: item["index"])
        vectors = [item["embedding"] for item in ordered]
        if len(vectors) != len(texts) or any(
            not isinstance(vector, list) or not vector or
            any(not isinstance(value, (int, float)) for value in vector)
            for vector in vectors
        ):
            return None
        dimensions = len(vectors[0])
        if any(len(vector) != dimensions for vector in vectors):
            return None
        return [[float(value) for value in vector] for vector in vectors]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        return None


@lru_cache(maxsize=1)
def _cached_document_vectors(model: str, documents: tuple) -> Optional[tuple]:
    # Cache only approved document vectors; changing document content changes the key.
    vectors = _embed(list(documents))
    return tuple(tuple(vector) for vector in vectors) if vectors else None


def semantic_scores(query: str, records: list) -> Optional[List[float]]:
    model = os.getenv("AI_EMBEDDING_MODEL", "").strip()
    if not model or not records or not is_configured():
        return None
    documents = tuple(
        " ".join([record.get("topic", ""), record.get("question", ""),
                  " ".join(record.get("keywords", [])), record.get("answer", "")])
        for record in records
    )
    doc_vectors = _cached_document_vectors(model, documents)
    query_vectors = _embed([query])
    if not doc_vectors or not query_vectors:
        return None
    q = query_vectors[0]

    def cosine(left, right):
        if len(left) != len(right):
            return -1.0
        left_norm = sum(value * value for value in left) ** 0.5
        right_norm = sum(value * value for value in right) ** 0.5
        if not left_norm or not right_norm:
            return -1.0
        return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)

    return [cosine(q, vector) for vector in doc_vectors]
