"""Connectors to the other teammates' work. Contracts are ASSUMPTIONS - confirm with them."""
import csv, json, re, sys
from . import config

sys.path.insert(0, str(config.ROOT))
TIERS = ["critical", "high", "medium", "low"]  # most urgent first. Nejat: confirm names.

# ---- Nejat: triage/score.py -> score_answers(answers: dict) -> {"tier": str, "score": int}
def triage(answers: dict) -> tuple[str, int, str | None]:
    try:
        from triage.score import score_answers
        r = score_answers(answers)
        tier = str(r.get("tier", "high")).lower()
        return (tier if tier in TIERS else "high"), int(r.get("score", 0)), None
    except Exception:
        # Fail toward urgent support and flag for staff.
        return "high", 0, "TRIAGE_UNAVAILABLE"

# ---- Nejat: shared/fixed_text.json
def fixed_text() -> dict:
    p = config.ROOT / "shared" / "fixed_text.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def emergency(lang: str) -> str:
    e = fixed_text().get("emergency")
    if isinstance(e, dict):
        e = e.get(lang) or e.get("en")
    text = e if isinstance(e, str) and e else "If you are in danger, seek a safe place and local help."
    return text if "needs native-speaker review" in text else f"{text} [needs native-speaker review]"

# ---- Nejat: data/services.csv (columns assumed: id,name_en,name_am,name_om,type,region,phone,verified)
def directory(type_: str | None = None, region: str | None = None) -> list[dict]:
    p = config.ROOT / "data" / "services.csv"
    if not p.exists():
        return []
    out = []
    with p.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ok = str(row.get("verified", "")).strip().lower() in ("yes", "true", "1")
            row["status"] = "verified" if ok else "UNVERIFIED"
            if not ok:
                row["phone"] = "UNVERIFIED"  # never show an unchecked number
            if type_ and row.get("type") != type_:
                continue
            if region and row.get("region") != region:
                continue
            out.append(row)
    return out

# ---- Ayantu: ai/assistant.py -> chat(message: str, lang: str|None) -> {"reply": str, ...}
CODE_RE = re.compile(r"\b[A-Z2-9]{5}(?:[- ]?[A-Z2-9]{5}){3}\b", re.I)

def ask_assistant(message: str, lang: str | None) -> dict:
    message = CODE_RE.sub("[removed]", message)  # an L1 code must never reach the assistant
    try:
        from ai.assistant import chat
    except ImportError:
        return {"reply": "The assistant is not available now. Please see the service directory.",
                "status": "assistant_unavailable"}
    return chat(message, lang)  # ONLY message + language are passed. No records, no user ids.
