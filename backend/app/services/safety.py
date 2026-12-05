"""Conservative phrase checks; this is NOT emergency detection.

Only reviewed phrases should be added for Amharic and Afaan Oromo. The interface
must independently display verified support information.
"""
import re
import unicodedata

URGENT_PHRASES = {
    "en": ["in danger", "going to kill", "kill me", "hurt me", "hitting me",
           "being attacked", "suicide", "kill myself", "emergency",
           "someone is hurting me", "i am being threatened"],
    "am": [],
    "om": [],
}
PRIVATE_CASE_PATTERNS = [
    r"\bmy case\b", r"\bcase\s+(number|id|status)\b", r"\bmy report\b",
    r"\breport\s+(number|id|status)\b", r"\bshow\s+my\s+case\b",
]

def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())

def is_urgent(message: str, language: str) -> bool:
    text = _normalize(message)
    phrases = URGENT_PHRASES.get(language, []) + URGENT_PHRASES["en"]
    return any(_normalize(phrase) in text for phrase in phrases)

def asks_private_case(message: str) -> bool:
    text = _normalize(message)
    return any(re.search(pattern, text) for pattern in PRIVATE_CASE_PATTERNS)
