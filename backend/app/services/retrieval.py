"""Hybrid multilingual retrieval over approved records only.

Uses optional semantic embeddings when configured and healthy; otherwise it
falls back to deterministic weighted lexical retrieval.
"""
import os
import re
import unicodedata
from typing import List, Tuple
from app.data_loader import load_knowledge
from app.services import embeddings

STOPWORDS = {
    "en": {"the","a","an","is","are","to","of","and","or","in","on","for","what","how","can","i","do","does","this","that","it","my","me","you","with","be","where","please"},
    "am": set(), "om": set(),
}

def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())

def tokenize(text: str, language: str = "en") -> List[str]:
    words = re.findall(r"[\w\u1200-\u137F]+", normalize(text), flags=re.UNICODE)
    return [word for word in words if word not in STOPWORDS.get(language, set()) and len(word) > 1]

def score(record: dict, query_tokens: List[str], query_text: str = "") -> float:
    lang = record.get("language", "en")
    qset = set(query_tokens)
    question = set(tokenize(record.get("question", ""), lang))
    topic = set(tokenize(record.get("topic", ""), lang))
    keywords = set(tokenize(" ".join(record.get("keywords", [])), lang))
    answer = set(tokenize(record.get("answer", ""), lang))
    value = (3.0 * len(qset & question) + 2.5 * len(qset & keywords)
             + 1.5 * len(qset & topic) + 0.5 * len(qset & answer))
    searchable = normalize(" ".join([record.get("question", ""),
        record.get("topic", ""), " ".join(record.get("keywords", []))]))
    if query_text and len(normalize(query_text)) >= 4 and normalize(query_text) in searchable:
        value += 4.0
    return value

def retrieve_with_method(message: str, language: str, limit: int = 3) -> Tuple[List[dict], str]:
    if limit < 1:
        return [], "none"
    approved = [
        record for record in load_knowledge()
        if record.get("approved") is True
        and record.get("language") == language
        and isinstance(record.get("answer"), str)
        and record["answer"].strip()
        and record.get("id") and record.get("topic")
    ]
    if not approved:
        return [], "none"

    query_tokens = tokenize(message, language)
    if not query_tokens:
        return [], "none"

    lexical = [score(record, query_tokens, message) for record in approved]
    semantic = embeddings.semantic_scores(message, approved)
    if semantic and len(semantic) == len(approved):
        # A conservative floor avoids returning weak semantic matches as facts.
        candidates = []
        try:
            minimum_similarity = float(os.getenv("AI_SEMANTIC_MIN_SCORE", "0.35"))
        except ValueError:
            minimum_similarity = 0.35
        minimum_similarity = min(max(minimum_similarity, -1.0), 1.0)
        max_lexical = max(lexical) or 1.0
        for index, record in enumerate(approved):
            similarity = semantic[index]
            if similarity < minimum_similarity:
                continue
            lexical_norm = lexical[index] / max_lexical
            combined = 0.70 * similarity + 0.30 * lexical_norm
            candidates.append((combined, record))
        candidates.sort(key=lambda item: (-item[0], str(item[1].get("id", ""))))
        if candidates:
            return [record for _, record in candidates[:limit]], "hybrid_semantic"
        # Semantic model returned no sufficiently relevant match; use lexical.
    lexical_candidates = [
        (value, record) for value, record in zip(lexical, approved) if value > 0
    ]
    lexical_candidates.sort(key=lambda item: (-item[0], str(item[1].get("id", ""))))
    return [record for _, record in lexical_candidates[:limit]], "weighted_keyword"

def retrieve(message: str, language: str, limit: int = 3) -> List[dict]:
    """Backwards-compatible records-only retrieval helper."""
    return retrieve_with_method(message, language, limit)[0]
