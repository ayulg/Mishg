import os
import time

import jwt
import pytest
from cryptography.exceptions import InvalidTag

from security import audit, crypto, ratelimit, tokens
from security.config import get_settings
from security.db import get_connection
from security.main import app
from .conftest import bearer, login

PNG = b"\x89PNG\r\n\x1a\n" + b"synthetic-image-bytes" * 10
SECRET_TEXT = "FICTIONAL-STORY-SENTENCE-12345"


def new_case(client):
    r = client.post("/api/cases", json={"report": SECRET_TEXT})
    assert r.status_code == 200
    return r.json()


def staff_token(client, make_staff, role):
    u, p, uid = make_staff(role)
    return login(client, u, p), u, uid


def verify_by_code(client, case, channel="phone", address="+251900000123"):
    h = bearer(case["token"])
    code = client.post("/api/cases/me/verify/start", json={"channel": channel, "address": address}, headers=h).json()["demo_code"]
    assert client.post("/api/cases/me/verify/confirm", json={"code": code}, headers=h).status_code == 200


def share(client, case, contact="CONTACT_TEST_TOKEN"):
    verify_by_code(client, case)
    r = client.post("/api/cases/me/request-contact", json={"contact": contact, "consent": True},
                    headers=bearer(case["token"]))
    assert r.status_code == 200


def raw_db_bytes():
    path = os.environ["DATABASE_PATH"]
    return b"".join(open(p, "rb").read() for p in (path, path + "-wal") if os.path.exists(p))


# ================= crypto =================
def test_encrypt_roundtrip_and_tamper_detection():
    key = crypto.new_key()
    nonce, ct = crypto.encrypt(key, b"hello", b"aad")
    assert crypto.decrypt(key, nonce, ct, b"aad") == b"hello"
    with pytest.raises(InvalidTag):
        crypto.decrypt(key, nonce, ct[:-1] + bytes([ct[-1] ^ 1]), b"aad")   # flipped a bit
    with pytest.raises(InvalidTag):
        crypto.decrypt(crypto.new_key(), nonce, ct, b"aad")                # wrong key
    with pytest.raises(InvalidTag):
        crypto.decrypt(key, nonce, ct, b"other-case")                       # moved to another case


# ================= Level 1 =================
def test_level1_lifecycle_and_nothing_readable_at_rest(client):
    c = new_case(client)
    assert client.get("/api/cases/me", headers=bearer(c["token"])).json()["report"] == SECRET_TEXT
    t = client.post("/api/cases/access", json={"case_id": c["case_id"], "access_code": c["access_code"].lower()}).json()["token"]
    assert client.get("/api/cases/me", headers=bearer(t)).status_code == 200

    bad = client.post("/api/cases/access", json={"case_id": c["case_id"], "access_code": "WRONG-CODE"})
    unk = client.post("/api/cases/access", json={"case_id": "MG-AAAA-BBBB", "access_code": "WRONG-CODE"})
    assert bad.status_code == unk.status_code == 401 and bad.json() == unk.json()
    assert SECRET_TEXT.encode() not in raw_db_bytes()


def test_level1_invisible_to_staff_even_by_probing(client, make_staff):
    c = new_case(client)
    tok, _, _ = staff_token(client, make_staff, "case_officer")
    assert all(q["id"] != c["case_id"] for q in client.get("/api/staff/queue", headers=bearer(tok)).json())
    assert client.post(f"/api/staff/cases/{c['case_id']}/claim", headers=bearer(tok)).status_code == 409
    private = client.get(f"/api/staff/cases/{c['case_id']}", headers=bearer(tok))
    missing = client.get("/api/staff/cases/MG-ZZZZ-ZZZZ", headers=bearer(tok))
    assert private.status_code == missing.status_code == 404 and private.json() == missing.json()  # no existence oracle


def test_level1_activity_leaves_no_case_id_in_audit_log(client):
    c = new_case(client); h = bearer(c["token"])
    client.post("/api/cases/me/retaliation", json={"note": "x"}, headers=h)
    client.post("/api/cases/me/evidence", files={"file": ("a.png", PNG, "image/png")}, headers=h)
    client.get("/api/cases/me/evidence/1/verify", headers=h)
    client.post("/api/cases/access", json={"case_id": c["case_id"], "access_code": c["access_code"]})
    conn = get_connection()
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE case_id=?", (c["case_id"],)).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE action IN ('case_created','case_access','retaliation_logged','evidence_added')").fetchone()[0] >= 4
    conn.close()


def test_retaliation_log_is_encrypted_and_readable_by_owner(client):
    c = new_case(client); h = bearer(c["token"])
    note = "FICTIONAL-RETALIATION-NOTE-777"
    assert client.post("/api/cases/me/retaliation", json={"note": note, "occurred_on": "2026-11-20"}, headers=h).status_code == 200
    items = client.get("/api/cases/me/retaliation", headers=h).json()
    assert items[0]["note"] == note and items[0]["occurred_on"] == "2026-11-20"
    assert note.encode() not in raw_db_bytes()


# ================= Level 2: consent =================
def test_consent_flow_and_withdrawal(client, make_staff):
    c = new_case(client); h = bearer(c["token"])
    assert client.post("/api/cases/me/request-contact", json={"contact": "CONTACT_TEST_TOKEN", "consent": False}, headers=h).status_code == 400
    share(client, c)
    t1, _, _ = staff_token(client, make_staff, "case_officer")
    t2, _, _ = staff_token(client, make_staff, "case_officer")
    q = client.get("/api/staff/queue", headers=bearer(t1)).json()
    assert any(x["id"] == c["case_id"] for x in q) and "report" not in str(q)
    assert client.post(f"/api/staff/cases/{c['case_id']}/claim", headers=bearer(t1)).status_code == 200
    got = client.get(f"/api/staff/cases/{c['case_id']}", headers=bearer(t1)).json()
    assert got["report"] == SECRET_TEXT and got["contact"] == "CONTACT_TEST_TOKEN"
    assert client.get(f"/api/staff/cases/{c['case_id']}", headers=bearer(t2)).status_code == 404   # other officer
    assert client.post(f"/api/staff/cases/{c['case_id']}/claim", headers=bearer(t2)).status_code == 409

    assert client.post("/api/cases/me/withdraw", headers=h).status_code == 200
    assert client.get(f"/api/staff/cases/{c['case_id']}", headers=bearer(t1)).status_code == 404   # access gone
    conn = get_connection()
    assert conn.execute("SELECT 1 FROM identity_link WHERE case_id=?", (c["case_id"],)).fetchone() is None
    conn.close()


# ================= RBAC =================
def test_admin_cannot_read_any_case_content(client, make_staff):
    c = new_case(client); share(client, c)
    admin_tok, _, _ = staff_token(client, make_staff, "admin")
    assert client.get(f"/api/staff/cases/{c['case_id']}", headers=bearer(admin_tok)).status_code == 403
    assert client.get("/api/staff/queue", headers=bearer(admin_tok)).status_code == 403
    assert client.post(f"/api/staff/cases/{c['case_id']}/claim", headers=bearer(admin_tok)).status_code == 403


def test_officer_cannot_use_admin_endpoints(client, make_staff):
    tok, _, _ = staff_token(client, make_staff, "case_officer")
    for method, url in (("GET", "/api/admin/users"), ("GET", "/api/audit/verify"), ("GET", "/api/audit/recent")):
        assert client.request(method, url, headers=bearer(tok)).status_code == 403
    assert client.post("/api/admin/users", headers=bearer(tok),
                       json={"username": "evil-user", "password": "a-very-long-password", "role": "admin"}).status_code == 403


def test_token_types_are_not_interchangeable(client, make_staff):
    c = new_case(client)
    tok, _, _ = staff_token(client, make_staff, "case_officer")
    assert client.get("/api/staff/queue", headers=bearer(c["token"])).status_code == 401   # survivor token on staff route
    assert client.get("/api/cases/me", headers=bearer(tok)).status_code == 401              # staff token on survivor route


def test_every_protected_route_denies_anonymous_callers(client):
    """Deny by default: if someone adds an endpoint and forgets authentication, this fails."""
    public = {("POST", "/api/cases"), ("POST", "/api/cases/access"), ("POST", "/api/auth/login")}
    checked = 0
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api"):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, path) in public:
                continue
            url = path.replace("{case_id}", "MG-AAAA-BBBB").replace("{evidence_id}", "1").replace("{user_id}", "1")
            r = client.request(method, url, json={})
            assert r.status_code == 401, f"{method} {path} answered {r.status_code} without a token"
            checked += 1
    assert checked >= 18


# ================= staff JWT =================
def test_forged_expired_and_none_algorithm_tokens_are_rejected(client, make_staff):
    _, _, uid = make_staff("admin")
    good = tokens.issue_staff_token(uid)
    assert client.get("/api/admin/users", headers=bearer(good)).status_code == 200
    payload = jwt.decode(good, options={"verify_signature": False})

    forged = jwt.encode(payload, "x" * 40, algorithm="HS256")                  # wrong secret
    none_alg = jwt.encode(payload, "", algorithm="none")                      # "alg: none" trick
    expired = tokens.issue_staff_token(uid, ttl=-10)
    for bad in (forged, none_alg, expired, "not-a-token"):
        assert client.get("/api/admin/users", headers=bearer(bad)).status_code == 401


def test_logout_revokes_token_and_deactivation_takes_effect_immediately(client, make_staff):
    tok, _, _ = staff_token(client, make_staff, "case_officer")
    assert client.get("/api/staff/queue", headers=bearer(tok)).status_code == 200
    assert client.post("/api/auth/logout", headers=bearer(tok)).status_code == 200
    assert client.get("/api/staff/queue", headers=bearer(tok)).status_code == 401

    admin_tok, _, _ = staff_token(client, make_staff, "admin")
    victim_tok, _, victim_id = staff_token(client, make_staff, "case_officer")
    assert client.post(f"/api/admin/users/{victim_id}/deactivate", headers=bearer(admin_tok)).status_code == 200
    assert client.get("/api/staff/queue", headers=bearer(victim_tok)).status_code == 401       # still-valid token, dead account


def test_role_comes_from_database_not_token(client, make_staff):
    tok, _, uid = staff_token(client, make_staff, "admin")
    assert client.get("/api/admin/users", headers=bearer(tok)).status_code == 200
    conn = get_connection(); conn.execute("UPDATE users SET role='case_officer' WHERE id=?", (uid,)); conn.commit(); conn.close()
    assert client.get("/api/admin/users", headers=bearer(tok)).status_code == 403              # demoted at once


# ================= login protection =================
def test_account_lockout_applies_to_real_and_nonexistent_usernames_alike(client, make_staff):
    u, p, _ = make_staff("case_officer")
    real = [client.post("/api/auth/login", json={"username": u, "password": "wrong-password"}).status_code for _ in range(6)]
    ratelimit._hits.clear()   # separate the per-IP limiter from the per-account lockout under test
    nonexistent = [client.post("/api/auth/login", json={"username": "no-such-user", "password": "wrong-password"}).status_code for _ in range(6)]
    assert real == nonexistent == [401] * 5 + [429]                                           # no way to tell them apart
    assert client.post("/api/auth/login", json={"username": u, "password": p}).status_code == 429   # even the right password waits


def test_per_ip_login_rate_limit(client):
    codes = [client.post("/api/auth/login", json={"username": f"user{i}", "password": "x"}).status_code for i in range(12)]
    assert codes[:10] == [401] * 10 and 429 in codes[10:]


# ================= admin accounts =================
def test_admin_manages_accounts(client, make_staff):
    admin_tok, admin_name, admin_id = staff_token(client, make_staff, "admin")
    h = bearer(admin_tok)
    weak = client.post("/api/admin/users", headers=h, json={"username": "new-officer", "password": "short", "role": "case_officer"})
    assert weak.status_code == 422                                                              # password policy
    ok = client.post("/api/admin/users", headers=h, json={"username": "new-officer", "password": "a-long-enough-pass", "role": "case_officer"})
    assert ok.status_code == 201
    assert client.post("/api/admin/users", headers=h, json={"username": "new-officer", "password": "a-long-enough-pass", "role": "case_officer"}).status_code == 409
    assert login(client, "new-officer", "a-long-enough-pass")
    assert client.post(f"/api/admin/users/{admin_id}/deactivate", headers=h).status_code == 400   # cannot lock yourself out
    assert "password" not in str(client.get("/api/admin/users", headers=h).json())


# ================= audit log =================
def test_audit_chain_detects_tampering(client, make_staff):
    new_case(client)
    tok, _, _ = staff_token(client, make_staff, "admin")
    res = client.get("/api/audit/verify", headers=bearer(tok)).json()
    assert res["ok"] is True and res["entries"] >= 2
    conn = get_connection()
    victim = conn.execute("SELECT id FROM audit_log ORDER BY id LIMIT 1 OFFSET 1").fetchone()["id"]
    conn.execute("UPDATE audit_log SET action='nothing_happened' WHERE id=?", (victim,))
    conn.commit(); conn.close()
    bad = audit.verify_chain()
    assert bad["ok"] is False and bad["first_bad_id"] == victim


# ================= evidence =================
def test_evidence_hash_receipt_and_tampering(client):
    c = new_case(client); h = bearer(c["token"])
    r = client.post("/api/cases/me/evidence", files={"file": ("shot.png", PNG, "image/png")}, headers=h)
    assert r.status_code == 200
    ev = r.json()
    assert ev["sha256"] == crypto.sha256_hex(PNG)
    assert ev["receipt"] == crypto.receipt_signature(get_settings().master_key, ev["sha256"], ev["size_bytes"], ev["timestamp"])
    assert client.get("/api/cases/me/evidence", headers=h).json()[0]["receipt"] == ev["receipt"]       # reproducible
    assert client.get(f"/api/cases/me/evidence/{ev['id']}/verify", headers=h).json()["verified"] is True

    conn = get_connection()
    name = conn.execute("SELECT stored_name FROM evidence WHERE id=?", (ev["id"],)).fetchone()["stored_name"]
    conn.close()
    path = os.path.join(os.environ["UPLOAD_DIR"], name)
    blob = bytearray(open(path, "rb").read()); blob[5] ^= 1
    open(path, "wb").write(bytes(blob))
    res = client.get(f"/api/cases/me/evidence/{ev['id']}/verify", headers=h).json()
    assert res["verified"] is False and res["reason"] == "file_altered"


def test_upload_validation(client, monkeypatch):
    from security import routes
    c = new_case(client); h = bearer(c["token"])
    assert client.post("/api/cases/me/evidence", files={"file": ("x.exe", b"MZ\x90\x00\xff\xfe", "application/octet-stream")}, headers=h).status_code == 415
    assert client.post("/api/cases/me/evidence", files={"file": ("empty.png", b"", "image/png")}, headers=h).status_code == 415
    # the client's claimed type is ignored: an executable renamed .png is still rejected
    assert client.post("/api/cases/me/evidence", files={"file": ("unknown.bin", b"MZ\x90\x00\xff\xfe", "image/png")}, headers=h).status_code == 415

    monkeypatch.setattr(routes, "MAX_EVIDENCE_FILES", 2)
    for _ in range(2):
        assert client.post("/api/cases/me/evidence", files={"file": ("a.png", PNG, "image/png")}, headers=h).status_code == 200
    assert client.post("/api/cases/me/evidence", files={"file": ("a.png", PNG, "image/png")}, headers=h).status_code == 409


def test_oversized_upload_is_rejected(client):
    c = new_case(client)
    big = PNG + b"0" * (11_500_000)
    r = client.post("/api/cases/me/evidence", files={"file": ("big.png", big, "image/png")}, headers=bearer(c["token"]))
    assert r.status_code == 413


# ================= deletion =================
def test_survivor_can_erase_everything(client):
    c = new_case(client); h = bearer(c["token"])
    client.post("/api/cases/me/retaliation", json={"note": "x"}, headers=h)
    ev = client.post("/api/cases/me/evidence", files={"file": ("a.png", PNG, "image/png")}, headers=h).json()
    share(client, c)
    conn = get_connection()
    name = conn.execute("SELECT stored_name FROM evidence WHERE id=?", (ev["id"],)).fetchone()["stored_name"]
    conn.close()
    path = os.path.join(os.environ["UPLOAD_DIR"], name)
    assert os.path.exists(path)

    assert client.delete("/api/cases/me", headers=h).status_code == 200
    assert not os.path.exists(path)
    conn = get_connection()
    for table in ("cases", "case_content", "identity_link", "evidence", "retaliation_log"):
        col = "id" if table == "cases" else "case_id"
        assert conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col}=?", (c["case_id"],)).fetchone()[0] == 0
    conn.close()
    assert client.get("/api/cases/me", headers=h).status_code == 401                            # session gone
    assert client.post("/api/cases/access", json={"case_id": c["case_id"], "access_code": c["access_code"]}).status_code == 401
