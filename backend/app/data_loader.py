import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load(name: str):
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_knowledge() -> list:
    return _load("knowledge_base.json")


@lru_cache(maxsize=1)
def load_messages() -> dict:
    return _load("fixed_messages.json")


def reload_data() -> None:
    load_knowledge.cache_clear()
    load_messages.cache_clear()
