import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # repo root (has triage/, ai/, data/, shared/)

def get(name: str, default: str = "") -> str:
    return os.getenv(name, default)

def demo() -> bool:
    return get("DEMO_MODE", "0") == "1"
