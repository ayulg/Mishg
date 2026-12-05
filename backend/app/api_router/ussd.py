"""USSD (Africa's Talking style form POST). Stateless: the 'text' field carries the path, e.g. '2*1*2*1'.
The carrier already verified the phone number, so OTP is skipped on this channel.
Caveats: Ge'ez script on USSD depends on handset/operator support - test on real phones.
Restrict this endpoint to the gateway (IP allowlist / secret path) - UNVERIFIED, depends on provider."""
import re

from fastapi import APIRouter, Form
from fastapi.responses import PlainTextResponse
from .. import adapters, workflows

router = APIRouter(tags=["USSD"])
LANGS = {"1": "am", "2": "en", "3": "om"}
PHONE_NUMBER = re.compile(r"(?<!\w)\+?\d[\d(). -]{5,}\d(?!\w)")
EN = {  # am/om: Nejat adds fixed_text.json -> "ussd": {"am": {...}}  (needs native-speaker review)
    "menu": "1 Request support\n2 Find services\n3 Safety info\n4 Delete my request",
    "danger": "Are you in danger right now?\n1 Yes\n2 No",
    "consent": "We will save your phone number so a case officer can contact you.\n1 Agree\n2 Cancel",
    "done": "Request received. Ticket: {t}. Your phone may keep this message.",
    "cancel": "Cancelled. Nothing was saved.",
    "invalid": "Invalid choice.",
    "nosvc": "Service information is unavailable. Please use the app.",
    "delete_prompt": "Enter your ticket to delete your request.",
    "delete_confirm": "Delete this request?\n1 Yes\n2 No",
    "deleted": "Request deleted. Contact removed.",
    "not_found": "Request not found.",
}

def tx(key: str, lang: str) -> str:
    configured = adapters.fixed_text().get("ussd", {}).get(lang, {}).get(key)
    text = configured or EN[key]
    return text if "needs native-speaker review" in text else f"{text} [needs native-speaker review]"

def screen(prefix: str, message: str) -> str:
    return f"{prefix} {message}"[:182]

def emergency_screen(lang: str, prefix: str = "END", suffix: str = "") -> str:
    message = adapters.emergency(lang)
    match = PHONE_NUMBER.search(message)
    if not match:
        return screen(prefix, f"{message}{suffix}")
    number = match.group().strip()
    remainder = f"{message[:match.start()]} {message[match.end():]}".strip(" ,;:-\n")
    available = max(0, 182 - len(prefix) - len(number) - len(suffix) - 2)
    return f"{prefix} {number} {remainder[:available]}{suffix}".rstrip()

def repeat_message(lang: str) -> str:
    message = adapters.fixed_text().get("l2_repeat_message")
    if isinstance(message, dict):
        message = message.get(lang) or message.get("en")
    return message or "Please use your existing request. [needs native-speaker review]"

@router.post("/ussd", response_class=PlainTextResponse)
def ussd(phoneNumber: str = Form(""), text: str = Form(""),
         sessionId: str = Form(""), serviceCode: str = Form("")):
    p = text.split("*") if text else []
    if not p:
        return screen("CON", "Language / Qooqa\n1 Amharic\n2 English\n3 Afaan Oromoo")
    lang = LANGS.get(p[0])
    if not lang:
        return screen("END", tx("invalid", "en"))
    if len(p) == 1:
        return screen("CON", tx("menu", lang))
    if p[1] == "4":
        if len(p) == 2:
            return screen("CON", tx("delete_prompt", lang))
        if len(p) == 3:
            return screen("CON", tx("delete_confirm", lang))
        if len(p) == 4 and p[3] == "1":
            if not workflows.delete_contact_request(p[2]):
                return screen("END", tx("not_found", lang))
            return screen("END", tx("deleted", lang))
        return screen("END", tx("cancel", lang))
    if p[1] == "3":
        return emergency_screen(lang)
    if p[1] == "2":
        ok = [s for s in adapters.directory() if s["status"] == "verified"][:3]
        if not ok:
            return screen("END", tx("nosvc", lang))
        return screen("END", "\n".join(f"{s.get('name_en') or s.get('name')}: {s['phone']}" for s in ok))
    if p[1] == "1":
        if len(p) == 2:
            return screen("CON", tx("danger", lang))
        if p[2] == "1":
            if len(p) == 3:
                return emergency_screen(lang, "CON", "\n1 Continue")
            if len(p) == 4 and p[3] == "1":
                return screen("CON", tx("consent", lang))
            if len(p) == 5 and p[3] == "1" and p[4] == "1":
                if workflows.request_restriction(phoneNumber, urgent=True) is not None:
                    return screen("END", tx("invalid", lang))
                ticket, _ = workflows.create_l2(phoneNumber, lang, ["case_officer"],
                                                {"immediate_danger": True}, "ussd")
                return screen("END", tx("done", lang).format(t=ticket))
            if len(p) == 5 and p[3] == "1" and p[4] == "2":
                return screen("END", tx("cancel", lang))
            return screen("END", tx("cancel", lang))
        if len(p) == 3:
            return screen("CON", tx("consent", lang))
        if p[3] == "1":
            if workflows.request_restriction(phoneNumber, urgent=False):
                return screen("END", repeat_message(lang))
            ticket, _ = workflows.create_l2(phoneNumber, lang, ["case_officer"],
                                            {"immediate_danger": False}, "ussd")
            return screen("END", tx("done", lang).format(t=ticket))
        return screen("END", tx("cancel", lang))
    return screen("END", tx("invalid", lang))
