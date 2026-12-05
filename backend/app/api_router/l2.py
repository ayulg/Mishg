from typing import Any, Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from .. import adapters, config, db, security, workflows
from ..security import rate_limit

router = APIRouter(prefix="/l2", tags=["L2 support request"])
Lang = Literal["am", "en", "om"]

class StartBody(BaseModel):
    contact: str = Field(min_length=5, max_length=64)

class ConfirmBody(StartBody):
    code: str = Field(min_length=6, max_length=6)
    verification_token: str = Field(min_length=20, max_length=128)

class RequestBody(BaseModel):
    contact: str = Field(min_length=5, max_length=64)
    lang: Lang = "en"
    consent: bool
    needs: list[Literal["counselling", "case_officer", "referral"]] = Field(min_length=1)
    age_band: Literal["under18", "18plus"] | None = None
    answers: dict[str, Any] = {}            # triage answers (keys from triage/questions.json)
    token: str | None = None                # from /l2/verify/confirm

@router.post("/verify/start", dependencies=[Depends(rate_limit(5, 3600))])
def verify_start(b: StartBody):
    security.check_contact_rate_limit(b.contact, "verify_start", 5, 3600)
    token, code = security.start_verification(b.contact)
    return {"sent": True, "verification_token": token,
            **({"demo_code": code} if code else {})}

@router.post("/verify/confirm", dependencies=[Depends(rate_limit(10, 3600))])
def verify_confirm(b: ConfirmBody):
    security.check_contact_rate_limit(b.contact, "verify_confirm", 10, 3600)
    tok = security.confirm_verification(b.contact, b.code, b.verification_token)
    if not tok:
        raise HTTPException(400, "Wrong or expired code")
    return {"token": tok}

def _message(key: str, lang: str) -> str:
    value = adapters.fixed_text().get(key)
    if isinstance(value, dict):
        value = value.get(lang) or value.get("en")
    if not isinstance(value, str) or not value:
        value = {
            "l2_acknowledgement": "Your request was received. Keep your ticket safe.",
            "l2_repeat_message": "Please use your existing request.",
        }.get(key, "Information is not available.")
    return value if "needs native-speaker review" in value else f"{value} [needs native-speaker review]"

@router.post("/request")
def create_request(b: RequestBody, request: Request):
    if not b.consent:
        raise HTTPException(400, "Consent is required")
    if len(b.answers) > 40:
        raise HTTPException(400, "Too many answers")
    # Verification sits in front of the request. Switch with VERIFICATION_MODE=off|otp.
    if config.get("VERIFICATION_MODE", "otp") == "otp" and not security.token_ok(b.contact, b.token):
        raise HTTPException(401, "Phone verification required")
    tier, _, _ = adapters.triage(b.answers)
    urgent = tier == "critical" or b.answers.get("immediate_danger") is True
    if not urgent:
        security.check_ip_rate_limit(request, 10, 3600)
        security.check_contact_rate_limit(b.contact, "request", 10, 3600)
        action = workflows.request_restriction(b.contact, urgent, b.age_band)
        if action:
            raise HTTPException(429 if action != "message" else 409,
                                {"message": _message("l2_repeat_message", b.lang),
                                 "flag": "needs_senior_review" if action == "needs_senior_review" else None})
    # Mandatory-reporting rules are UNVERIFIED; legal review is required.
    ticket, _tier = workflows.create_l2(b.contact, b.lang, b.needs, b.answers, "web", b.age_band)
    return {"ticket": ticket, "message": _message("l2_acknowledgement", b.lang),
            "message_status": "needs native-speaker review"}

@router.get("/status/{ticket}", dependencies=[Depends(rate_limit(30, 3600))])
def status(ticket: str):
    r = db.run("SELECT status FROM l2_requests WHERE ticket=?", (ticket,), one=True)
    if not r:
        raise HTTPException(404, "Not found")
    refs = db.run("SELECT id,service_id,status,day,status_day FROM referrals WHERE ticket=? ORDER BY id",
                  (ticket,), all=True)
    security.audit("survivor", "view_status", ticket)
    return {"status": r["status"], "referrals": refs}
