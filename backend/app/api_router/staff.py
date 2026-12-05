from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .. import adapters, contact_store, db, security, workflows

router = APIRouter(prefix="/staff", tags=["staff (no L1 access)"])
RANK = {t: i for i, t in enumerate(adapters.TIERS)}

@router.get("/l2/queue")
def queue(role: str = Depends(security.require_staff)):
    """Sorted by urgency only."""
    rows = db.run("SELECT ticket,lang,needs,tier,status,day,channel "
                  "FROM l2_requests WHERE status!='closed' ORDER BY rowid", all=True)
    rows.sort(key=lambda r: RANK.get(r["tier"], 1))
    for row in rows:
        row["flags"] = [item["flag"] for item in db.run(
            "SELECT flag FROM l2_flags WHERE ticket=? ORDER BY flag", (row["ticket"],), all=True)]
        security.audit(role, "view_case", row["ticket"])
    return rows

class StatusBody(BaseModel):
    status: Literal["new", "in_progress", "closed"]

@router.post("/l2/{ticket}/status")
def set_status(ticket: str, b: StatusBody, role: str = Depends(security.require_staff)):
    row = db.run("SELECT 1 FROM l2_requests WHERE ticket=?", (ticket,), one=True)
    if not row:
        raise HTTPException(404, "Not found")
    db.run("UPDATE l2_requests SET status=? WHERE ticket=?", (b.status, ticket))
    if b.status == "closed":
        minor = db.run("SELECT 1 FROM l2_flags WHERE ticket=? AND flag='minor_protocol'",
                       (ticket,), one=True)
        contact = contact_store.get_contact(ticket) if not minor else None
        if contact is not None:
            security.start_cooldown(contact)
    security.audit(role, f"set_status:{b.status}", ticket)
    return {"ok": True}

@router.get("/l2/{ticket}/contact")
def get_l2_contact(ticket: str, role: str = Depends(security.require_role("case_officer"))):
    if not db.run("SELECT 1 FROM l2_requests WHERE ticket=?", (ticket,), one=True):
        raise HTTPException(404, "Not found")
    contact = contact_store.get_contact(ticket)
    if contact is None:
        raise HTTPException(404, "Not found")
    security.audit(role, "view_contact", ticket)
    return {"contact": contact}

@router.get("/audit")
def audit_log(role: dict = Depends(security.require_role("admin"))):
    return db.run("SELECT id,ts,actor,action,case_id FROM audit_log ORDER BY id", all=True)

class ReferralBody(BaseModel):
    ticket: str
    service_id: str

class ReferralStatusBody(BaseModel):
    status: Literal["accepted", "completed", "declined"]

@router.post("/referrals")
def referral(b: ReferralBody, role: str = Depends(security.require_staff)):
    if not workflows.create_referral(b.ticket, b.service_id):
        raise HTTPException(404, "Unknown ticket or service")
    security.audit(role, "create_referral", b.ticket)
    return {"ok": True}

@router.post("/referrals/{referral_id}/status")
def referral_status(referral_id: int, b: ReferralStatusBody,
                    role: str = Depends(security.require_staff)):
    referral = db.run("SELECT status,ticket FROM referrals WHERE id=?", (referral_id,), one=True)
    if not referral or not referral["ticket"]:
        raise HTTPException(404, "Not found")
    allowed = {
        "sent": {"accepted", "declined"},
        "accepted": {"completed", "declined"},
    }
    if b.status not in allowed.get(referral["status"], set()):
        raise HTTPException(409, "Invalid referral status transition")
    import datetime as dt
    day = dt.date.today().isoformat()
    db.run("UPDATE referrals SET status=?,status_day=? WHERE id=?",
           (b.status, day, referral_id))
    security.audit(role, f"set_referral_status:{b.status}", referral["ticket"])
    return {"ok": True, "status": b.status}
# NOTE: there is deliberately NO route here that reads L1.
