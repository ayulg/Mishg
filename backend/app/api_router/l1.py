import base64
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from security import audit, sessions, vault
from security.auth import current_case
from security.db import get_db
from security.routes import MAX_EVIDENCE_BYTES, MAX_EVIDENCE_FILES, sniff_type
from ..security import rate_limit

router = APIRouter(prefix="/l1", tags=["L1 private record"])
@router.post("/record", dependencies=[Depends(rate_limit(10, 3600))])
async def create_record(response: Response, text: str = Form(""),
                        lang: Literal["am", "en", "om"] = Form("en"),
                        files: list[UploadFile] = File(default=[]), conn=Depends(get_db)):
    """Compatibility route backed by Marta's case vault; codes are shown once."""
    response.headers["Cache-Control"] = "no-store"
    if len(text) > 20000:
        raise HTTPException(400, "Text too long")
    if not text.strip() and not files:
        raise HTTPException(400, "Nothing to save")
    if len(files) > MAX_EVIDENCE_FILES:
        raise HTTPException(400, "Too many files")
    uploads = []
    for f in files:
        data = await f.read(MAX_EVIDENCE_BYTES + 1)
        if len(data) > MAX_EVIDENCE_BYTES:
            raise HTTPException(413, "File too large")
        mime = sniff_type(data)
        if mime is None or not data:
            raise HTTPException(415, "Unsupported file type. Use PNG, JPEG, PDF or text.")
        uploads.append((data, mime))
    case_id, code, dek = vault.create_case(conn, text)
    try:
        receipts = [vault.add_evidence(conn, case_id, dek, data, mime)
                    for data, mime in uploads]
    except Exception:
        vault.delete_case(conn, case_id)
        raise
    token = sessions.create_session({"kind": "case", "case_id": case_id, "dek": dek})
    audit.log_event("survivor", "case_created")
    warning = "Save the access code now. It is shown once and cannot be recovered. [needs native-speaker review]"
    return {"case_id": case_id, "access_code": code, "token": token,
            "lang": lang, "receipts": receipts, "warning": warning}

class OpenBody(BaseModel):
    case_id: str = Field(max_length=32)
    access_code: str = Field(max_length=64)

class AppendBody(BaseModel):
    kind: Literal["event", "retaliation", "evidence"]
    text: str = ""
    files: list[str] = Field(default_factory=list)

@router.post("/open", dependencies=[Depends(rate_limit(20, 3600))])
def open_record(body: OpenBody, response: Response, conn=Depends(get_db)):
    """Open using both credentials in the POST body; neither is put in a URL."""
    response.headers["Cache-Control"] = "no-store"
    case_id = body.case_id.strip().upper()
    dek = vault.unlock_case(conn, case_id, body.access_code)
    if dek is None:
        audit.log_event("anonymous", "case_access_failed")
        raise HTTPException(401, "Invalid case ID or access code.")
    token = sessions.create_session({"kind": "case", "case_id": case_id, "dek": dek})
    audit.log_event("survivor", "case_access")
    return {"case_id": case_id, "token": token,
            "text": vault.read_report(conn, case_id, dek)}

@router.post("/append", dependencies=[Depends(rate_limit(20, 3600))])
def append_record(body: AppendBody, response: Response, case=Depends(current_case), conn=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    if len(body.text) > 10000 or len(body.files) > MAX_EVIDENCE_FILES:
        raise HTTPException(413, "Entry too large")
    if body.kind in ("event", "retaliation"):
        if not body.text:
            raise HTTPException(400, "Text is required")
        vault.add_retaliation(conn, case["case_id"], case["dek"], body.text, None)
        audit.log_event("survivor", "retaliation_logged")
        return {"ok": True}
    if not body.files:
        raise HTTPException(400, "Evidence files are required")
    receipts = []
    for encoded in body.files:
        try:
            data = base64.b64decode(encoded, validate=True)
        except ValueError:
            raise HTTPException(400, "Invalid evidence encoding") from None
        if len(data) > MAX_EVIDENCE_BYTES:
            raise HTTPException(413, "File too large")
        mime = sniff_type(data)
        if mime is None or not data:
            raise HTTPException(415, "Unsupported file type. Use PNG, JPEG, PDF or text.")
        receipts.append(vault.add_evidence(conn, case["case_id"], case["dek"], data, mime))
    audit.log_event("survivor", "evidence_added")
    return {"ok": True, "receipts": receipts}

@router.post("/verify", dependencies=[Depends(rate_limit(20, 3600))])
def verify_record(body: OpenBody, response: Response, conn=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    dek = vault.unlock_case(conn, body.case_id.strip().upper(), body.access_code)
    if dek is None:
        audit.log_event("anonymous", "case_access_failed")
        raise HTTPException(401, "Invalid case ID or access code.")
    audit.log_event("survivor", "case_access")
    return {"verified": True}

@router.post("/delete", dependencies=[Depends(rate_limit(10, 3600))])
def delete_record(response: Response, case=Depends(current_case), conn=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    vault.delete_case(conn, case["case_id"])
    sessions.destroy_session(case["token"])
    audit.log_event("survivor", "case_deleted")
    return {"ok": True}

