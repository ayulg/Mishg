
"""Language handling.

The frontend should explicitly send en, am, or om.
Amharic can also be detected from its Ethiopic script.
English and Afaan Oromo cannot be reliably distinguished automatically.
"""

from typing import Optional

SUPPORTED = ("en", "am", "om")


def has_ethiopic(text: str) -> bool:
    return any("\u1200" <= ch <= "\u137F" for ch in text)


def resolve_language(message: str, requested: Optional[str]) -> str:
    if requested in SUPPORTED:
        return requested

    if has_ethiopic(message):
        return "am"

    return "en"
