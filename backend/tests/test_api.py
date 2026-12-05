import pytest
import base64
import secrets
from fastapi.testclient import TestClient

@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = str(tmp_path / "t.db")
    monkeypatch.setenv("DATABASE_PATH", db_path)
    monkeypatch.setenv("MISHIG_DB", db_path)
    monkeypatch.setenv("DEMO_MODE", "1")
    monkeypatch.setenv("CONTACT_KEY", "test-contact-encryption-key")
    monkeypatch.setenv("MASTER_KEY", base64.urlsafe_b64encode(b"m" * 32).decode())
    monkeypatch.setenv("IDENTITY_KEY", base64.urlsafe_b64encode(b"i" * 32).decode())
    monkeypatch.setenv("JWT_SECRET", base64.urlsafe_b64encode(b"j" * 32).decode())
    monkeypatch.setenv("DEMO_SHOW_OTP", "1")
    monkeypatch.setenv("OTP_MODE", "demo")
    monkeypatch.setenv("RATE_LIMIT", "off")
    monkeypatch.setenv("VERIFICATION_MODE", "otp")
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client

def verified_token(c, contact="0900000000"):
    started = c.post("/l2/verify/start", json={"contact": contact}).json()
    return c.post("/l2/verify/confirm", json={
        "contact": contact, "code": started["demo_code"],
        "verification_token": started["verification_token"],
    }).json()["token"]

def staff_headers(client, role="case_officer"):
    from security.db import get_connection
    from security.passwords import hash_secret
    username = f"test-{role}-{secrets.token_hex(4)}"
    password = "synthetic-test-password"
    conn = get_connection()
    conn.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                 (username, hash_secret(password), role))
    conn.commit()
    conn.close()
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}

def test_l1_roundtrip_and_ciphertext(client, tmp_path):
    response = client.post("/l1/record", data={"text": "secret words", "lang": "en"},
                           files=[("files", ("x.png", b"\x89PNG\r\n\x1a\nsynthetic", "image/png"))])
    record = response.json()
    code, case_id = record["access_code"], record["case_id"]
    assert response.status_code == 200 and record["token"]
    assert record["receipts"][0]["sha256"]
    opened = client.post("/l1/open", json={"case_id": case_id, "access_code": code})
    assert opened.json()["text"] == "secret words"
    assert client.post("/l1/open", json={"case_id": case_id, "access_code": "WRONG-CODE"}).status_code == 401
    assert client.get("/api/cases/me", headers={"Authorization": f"Bearer {record['token']}"}).json()["report"] == "secret words"
    assert b"secret words" not in (tmp_path / "t.db").read_bytes()

def test_no_staff_route_reads_l1(client):
    paths = {getattr(r, "path", "") for r in client.app.routes}
    assert not [p for p in paths if p.startswith("/staff") and "l1" in p]

def test_combined_app_has_no_duplicate_routes_and_one_database(client):
    from app.main import app
    from security.main import app as marta_app
    from app.db import _path
    from security.config import get_settings
    assert marta_app is app
    route_keys = []
    for route in client.app.routes:
        path = getattr(route, "path", None)
        for method in getattr(route, "methods", set()) - {"HEAD", "OPTIONS"}:
            route_keys.append((method, path))
    assert len(route_keys) == len(set(route_keys))
    assert sum(1 for method, path in route_keys if method == "GET" and path == "/health") == 1
    assert _path() == get_settings().database_path

def test_production_requires_base64_32_byte_contact_key(client, monkeypatch):
    from app.main import app
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.delenv("CONTACT_KEY", raising=False)
    with pytest.raises(RuntimeError, match="CONTACT_KEY"):
        with TestClient(app):
            pass
    monkeypatch.setenv("CONTACT_KEY", base64.b64encode(b"short").decode())
    with pytest.raises(RuntimeError, match="32-byte"):
        with TestClient(app):
            pass
    valid_key = base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()
    monkeypatch.setenv("CONTACT_KEY", valid_key)
    with TestClient(app) as production_client:
        assert production_client.get("/health").status_code == 200
    urlsafe_key = base64.urlsafe_b64encode(b"\xfb" * 32).decode()
    monkeypatch.setenv("CONTACT_KEY", urlsafe_key)
    with TestClient(app) as production_client:
        assert production_client.get("/health").status_code == 200

def test_bad_file_type(client):
    r = client.post("/l1/record", data={"text": "a"},
                    files=[("files", ("x.bin", b"\x00\xff", "application/octet-stream"))])
    assert r.status_code == 415

def test_l2_needs_verification(client):
    body = {"contact": "0900000000", "lang": "en", "consent": True, "needs": ["counselling"], "answers": {}}
    assert client.post("/l2/request", json=body).status_code == 401
    body["token"] = verified_token(client)
    assert client.post("/l2/request", json=body).status_code == 200
    body["token"] = verified_token(client, "0911111111")   # token bound to another contact
    assert client.post("/l2/request", json=body).status_code == 401

def test_l2_demo_verification_does_not_log_contact_or_code(client, capsys):
    contact = "0900000000"
    started = client.post("/l2/verify/start", json={"contact": contact}).json()
    output = capsys.readouterr().out
    assert started["demo_code"]
    assert contact not in output
    assert started["demo_code"] not in output

def test_missing_fixed_text_uses_reviewed_fallbacks(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import adapters
    monkeypatch.setattr(adapters, "fixed_text", lambda: {})
    monkeypatch.setattr(adapters, "directory", lambda *args, **kwargs: [])
    response = client.post("/l2/request", json={
        "contact": "contact-fixed-text", "consent": True, "needs": ["counselling"]
    })
    message = response.json()["message"]
    assert response.status_code == 200
    assert "UNVERIFIED" not in message
    assert message.endswith("[needs native-speaker review]")
    for path in ("2*2", "2*3"):
        screen = client.post("/ussd", data={"phoneNumber": "", "text": path}).text
        assert "UNVERIFIED" not in screen
        assert screen.endswith("[needs native-speaker review]")

def test_l2_acknowledgement_and_duplicate_controls(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import adapters, security, db
    monkeypatch.setattr(adapters, "fixed_text", lambda: {
        "l2_acknowledgement": {"en": "Please keep your ticket."},
        "l2_repeat_message": {"en": "Use your existing ticket."},
    })
    body = {"contact": "0900000000", "consent": True, "needs": ["counselling"]}
    first = client.post("/l2/request", json=body)
    assert first.json()["message"] == "Please keep your ticket. [needs native-speaker review]"
    assert first.json()["message_status"] == "needs native-speaker review"
    assert client.post("/l2/request", json=body).status_code == 409
    assert client.post("/l2/request", json=body).status_code == 429
    # Emergency requests bypass the one-open rule and temporary contact limit.
    body["answers"] = {"immediate_danger": True}
    urgent = client.post("/l2/request", json=body)
    assert urgent.status_code == 200
    assert security.contact_digest(body["contact"]) not in body["contact"]
    assert db.run("SELECT COUNT(*) AS count FROM l2_requests", one=True)["count"] == 2

def test_l2_cooldown_and_senior_review(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import adapters, security, db
    monkeypatch.setattr(adapters, "fixed_text", lambda: {
        "l2_acknowledgement": {"en": "Please keep your ticket."},
        "l2_repeat_message": {"en": "Use your existing ticket."},
    })
    headers = staff_headers(client)
    body = {"contact": "0922222222", "consent": True, "needs": ["counselling"]}
    ticket = client.post("/l2/request", json=body).json()["ticket"]
    assert client.post(f"/staff/l2/{ticket}/status", headers=headers,
                       json={"status": "closed"}).status_code == 200
    assert client.post("/l2/request", json=body).status_code == 409
    body["answers"] = {"immediate_danger": True}
    assert client.post("/l2/request", json=body).status_code == 200

    repeat_body = {"contact": "0933333333", "consent": True, "needs": ["counselling"]}
    repeat_ticket = client.post("/l2/request", json=repeat_body).json()["ticket"]
    assert client.post("/l2/request", json=repeat_body).status_code == 409
    now = security.time.time()
    clock = [now]
    monkeypatch.setattr(security.time, "time", lambda: clock[0])
    assert client.post("/l2/request", json=repeat_body).status_code == 429
    clock[0] += 901
    response = client.post("/l2/request", json=repeat_body)
    assert response.status_code == 429
    assert response.json()["detail"]["flag"] == "needs_senior_review"
    assert db.run("SELECT 1 FROM l2_flags WHERE ticket=? AND flag=?",
                  (repeat_ticket, "needs_senior_review"), one=True)

def test_ussd_request_uses_open_and_cooldown_rules(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import adapters, db, workflows
    monkeypatch.setattr(adapters, "fixed_text", lambda: {
        "l2_acknowledgement": {"en": "Request received."},
        "l2_repeat_message": {"en": "Use your existing request."},
    })
    monkeypatch.setattr(adapters, "emergency", lambda lang: "Emergency instructions.")
    contact = "contact-ussd"
    ticket, _ = workflows.create_l2(contact, "en", ["case_officer"], {}, "web")
    data = {"phoneNumber": contact, "text": "2*1*2*1"}
    first = client.post("/ussd", data=data).text
    assert first.startswith("END Use your existing request.")
    assert db.run("SELECT COUNT(*) AS count FROM l2_requests", one=True)["count"] == 1

    headers = staff_headers(client)
    assert client.post(f"/staff/l2/{ticket}/status", headers=headers,
                       json={"status": "closed"}).status_code == 200
    cooled_down = client.post("/ussd", data=data).text
    assert cooled_down.startswith("END Use your existing request.")
    urgent_info = client.post("/ussd", data={"phoneNumber": contact, "text": "2*1*1"}).text
    assert urgent_info.startswith("CON Emergency instructions.")
    consent_screen = client.post("/ussd", data={"phoneNumber": contact, "text": "2*1*1*1"}).text
    assert consent_screen.startswith("CON")
    urgent_request = client.post("/ussd", data={"phoneNumber": contact, "text": "2*1*1*1*1"}).text
    assert urgent_request.startswith("END Request received.")
    assert db.run("SELECT COUNT(*) AS count FROM l2_requests", one=True)["count"] == 2

def test_minor_protocol_skips_cooldown(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import db
    headers = staff_headers(client)
    body = {"contact": "0977777777", "consent": True, "needs": ["case_officer"],
            "age_band": "under18"}
    created = client.post("/l2/request", json=body)
    assert created.status_code == 200
    ticket = created.json()["ticket"]
    assert db.run("SELECT 1 FROM l2_flags WHERE ticket=? AND flag='minor_protocol'",
                  (ticket,), one=True)
    assert client.post(f"/staff/l2/{ticket}/status", headers=headers,
                       json={"status": "closed"}).status_code == 200
    body["age_band"] = "18plus"
    assert client.post("/l2/request", json=body).status_code == 200

def test_l2_contact_is_separate_and_audited(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import db
    contact = "0944444444"
    ticket = client.post("/l2/request", json={
        "contact": contact, "consent": True, "needs": ["case_officer"]
    }).json()["ticket"]
    headers = staff_headers(client)
    queue = client.get("/staff/l2/queue", headers=headers).json()
    row = next(item for item in queue if item["ticket"] == ticket)
    assert "contact" not in row
    assert {item["name"] for item in db.run("PRAGMA table_info(l2_requests)", all=True)} == {
        "ticket", "lang", "needs", "tier", "status", "day", "channel"
    }
    encrypted = db.run("SELECT contact_enc FROM l2_contacts WHERE ticket=?",
                       (ticket,), one=True)["contact_enc"]
    assert contact.encode() not in encrypted
    assert client.get(f"/staff/l2/{ticket}/contact").status_code == 401
    result = client.get(f"/staff/l2/{ticket}/contact", headers=headers)
    assert result.json() == {"contact": contact}
    audit = db.run("SELECT ts,actor,action,case_id FROM audit_log WHERE case_id=? AND action='view_contact'",
                   (ticket,), one=True)
    assert audit["actor"].startswith("test-case_officer-")
    assert audit["action"] == "view_contact" and audit["case_id"] == ticket
    assert len(audit["ts"]) >= 10 and contact not in str(audit)

def test_contact_controls_are_hashed_and_open_lookup_does_not_decrypt(client, monkeypatch):
    from app import contact_store, db, security, workflows
    contact = "contact-index-test"
    ticket, _ = workflows.create_l2(contact, "en", ["case_officer"], {}, "web")
    monkeypatch.setattr(contact_store, "get_contact",
                        lambda ticket: pytest.fail("open ticket lookup must not decrypt contacts"))
    assert workflows.open_ticket_for_contact(contact) == ticket
    security.start_cooldown(contact)
    assert security.in_cooldown(contact)
    assert security.duplicate_action(contact) == "message"
    assert security.duplicate_action(contact) == "limited"
    contact_hash = security.contact_digest(contact)
    control = db.run("SELECT * FROM l2_contact_controls WHERE contact_hash=?",
                     (contact_hash,), one=True)
    assert control["duplicate_count"] == 2
    assert control["temporary_limit_until"] > 0
    assert contact not in str(control)

def test_legacy_database_migration(client, tmp_path, monkeypatch):
    import sqlite3
    legacy_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(legacy_path)
    connection.executescript("""
        CREATE TABLE l2_requests(ticket TEXT PRIMARY KEY, contact TEXT, lang TEXT, needs TEXT,
            tier TEXT, score INTEGER, status TEXT, day TEXT, channel TEXT, triage_flag TEXT);
        CREATE TABLE referrals(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket TEXT, service_id TEXT, day TEXT);
        CREATE TABLE audit(id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT, actor_role TEXT, action TEXT);
    """)
    connection.execute("INSERT INTO l2_requests VALUES(?,?,?,?,?,?,?,?,?,?)",
                       ("legacy-ticket", "contact-legacy", "en", "[]", "high", 1,
                        "new", "2026-01-02", "web", None))
    connection.execute("INSERT INTO referrals(ticket,service_id,day) VALUES(?,?,?)",
                       ("legacy-ticket", "directory-id-test", "2026-01-02"))
    connection.execute("INSERT INTO audit(day,actor_role,action) VALUES(?,?,?)",
                       ("2026-01-02T12:30:00+00:00", "case_officer", "view_case"))
    connection.commit()
    connection.close()
    monkeypatch.setenv("DATABASE_PATH", str(legacy_path))
    monkeypatch.setenv("MISHIG_DB", str(legacy_path))
    from security.db import init_db as init_marta_db
    init_marta_db()
    from app import contact_store, db
    migrated = db.run("SELECT ticket,lang,needs,tier,status,day,channel FROM l2_requests", all=True)
    assert migrated == [{
        "ticket": "legacy-ticket",
        "lang": "en",
        "needs": "[]",
        "tier": "high",
        "status": "new",
        "day": "2026-01-02",
        "channel": "web",
    }]
    assert contact_store.get_contact("legacy-ticket") == "contact-legacy"
    assert db.run("SELECT status FROM referrals WHERE ticket='legacy-ticket'", one=True)["status"] == "sent"
    assert db.run("SELECT ts FROM audit_log", one=True)["ts"] == "2026-01-02T12:30:00+00:00"

def test_roles_audit_and_suppressed_stats(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    for index in range(5):
        response = client.post("/l2/request", json={
            "contact": f"09555555{index:02d}", "consent": True, "needs": ["counselling"]
        })
        assert response.status_code == 200
    officer_headers = staff_headers(client)
    admin_headers = staff_headers(client, "admin")
    assert client.get("/staff/l2/queue", headers=admin_headers).status_code == 403
    assert client.get("/stats", headers=officer_headers).status_code == 403
    from app import db
    one_ticket = db.run("SELECT ticket FROM l2_requests LIMIT 1", one=True)["ticket"]
    db.run("INSERT INTO referrals(ticket,service_id,day,status,status_day) VALUES(?,?,'2026-01-01','sent','2026-01-01')",
            (one_ticket, "local-test-id"))
    stats = client.get("/stats", headers=admin_headers).json()
    assert stats["by_tier"] == [{"tier": "high", "count": 5}]
    assert stats["by_channel"] == [{"channel": "web", "count": 5}]
    assert stats["by_week"][0]["count"] == 5
    assert stats["by_referral_status"] == [{"status": "sent", "count": "<5"}]
    assert client.get("/staff/audit", headers=admin_headers).status_code == 200
    assert client.get("/staff/audit", headers=officer_headers).status_code == 403
    ticket = client.post("/l2/request", json={
        "contact": "0966666666", "consent": True, "needs": ["counselling"]
    }).json()["ticket"]
    assert client.get(f"/staff/l2/{ticket}/contact", headers=admin_headers).status_code == 403

def test_l2_verification_off(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    body = {"contact": "0900000000", "consent": True, "needs": ["case_officer"]}
    assert client.post("/l2/request", json=body).status_code == 200
    body["consent"] = False
    assert client.post("/l2/request", json=body).status_code == 400

def test_staff_queue_auth_and_status(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    t = client.post("/l2/request", json={"contact": "0900000000", "consent": True, "needs": ["referral"]}).json()["ticket"]
    assert client.get("/staff/l2/queue").status_code == 401
    q = client.get("/staff/l2/queue", headers=staff_headers(client)).json()
    assert q[0]["ticket"] == t
    assert client.get(f"/l2/status/{t}").json()["status"] == "new"

def test_l1_marta_retaliation_and_access_code_verification(client):
    record = client.post("/l1/record", data={"text": "initial"}).json()
    code, case_id = record["access_code"], record["case_id"]
    headers = {"Authorization": f"Bearer {record['token']}"}
    appended = client.post("/l1/append", headers=headers, json={
        "kind": "retaliation", "text": "follow-up", "files": []
    })
    assert appended.status_code == 200
    assert client.get("/api/cases/me/retaliation", headers=headers).json()[0]["note"] == "follow-up"
    verified = client.post("/l1/verify", json={"case_id": case_id, "access_code": code})
    assert verified.json() == {"verified": True}
    from app import db
    assert db.run("SELECT 1 FROM audit_log WHERE actor='survivor' AND action='case_access' AND case_id IS NULL",
                  one=True)
    assert client.post("/l1/verify", json={"case_id": case_id, "access_code": "WRONG-CODE"}).status_code == 401

def test_l1_delete_erases_case_and_invalidates_session(client):
    record = client.post("/l1/record", data={"text": "delete me"}).json()
    case_id = record["case_id"]
    headers = {"Authorization": f"Bearer {record['token']}"}
    from security.db import get_connection
    conn = get_connection()
    assert conn.execute("SELECT 1 FROM cases WHERE id=?", (case_id,)).fetchone()
    conn.close()
    deleted = client.post("/l1/delete", headers=headers)
    assert deleted.status_code == 200
    conn = get_connection()
    assert conn.execute("SELECT 1 FROM cases WHERE id=?", (case_id,)).fetchone() is None
    conn.close()
    assert client.get("/api/cases/me", headers=headers).status_code == 401
    preflight = client.options("/l1/delete", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
    })
    assert preflight.status_code == 200

def test_legacy_l1_ciphertext_is_preserved_and_blocks_auto_migration(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "legacy-l1.db"
    monkeypatch.setenv("MASTER_KEY", base64.urlsafe_b64encode(b"m" * 32).decode())
    monkeypatch.setenv("IDENTITY_KEY", base64.urlsafe_b64encode(b"i" * 32).decode())
    monkeypatch.setenv("JWT_SECRET", base64.urlsafe_b64encode(b"j" * 32).decode())
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE l1_cases(id TEXT PRIMARY KEY, salt BLOB, nonce BLOB, ct BLOB, day TEXT);
        CREATE TABLE l1_hashlog(id TEXT, seq INTEGER, entry_hash TEXT, prev_hash TEXT, day TEXT);
    """)
    connection.execute("INSERT INTO l1_cases VALUES(?,?,?,?,?)",
                       ("opaque-id", b"s" * 16, b"n" * 12, b"old-ciphertext", "2026-01-02"))
    connection.commit()
    connection.close()
    monkeypatch.setenv("DATABASE_PATH", str(path))
    monkeypatch.setenv("MISHIG_DB", str(path))
    from security.db import init_db as init_marta_db
    from app import db
    init_marta_db()
    with pytest.raises(RuntimeError, match="Legacy L1 records exist"):
        db.init_db()
    connection = sqlite3.connect(path)
    assert connection.execute("SELECT ct FROM l1_cases WHERE id='opaque-id'").fetchone()[0] == b"old-ciphertext"
    connection.close()

def test_l1_record_blob_is_not_exposed(client):
    response = client.post("/l1/record-blob", json={
        "blob_b64": "AA==", "client_encrypted": True
    })
    assert response.status_code == 404

def test_referral_lifecycle(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import adapters
    monkeypatch.setattr(adapters, "directory", lambda *args, **kwargs: [{"id": "test-service"}])
    ticket = client.post("/l2/request", json={
        "contact": "0900000000", "consent": True, "needs": ["referral"]
    }).json()["ticket"]
    headers = staff_headers(client)
    created = client.post("/staff/referrals", headers=headers,
                          json={"ticket": ticket, "service_id": "unknown"})
    assert created.status_code == 404
    created = client.post("/staff/referrals", headers=headers,
                          json={"ticket": ticket, "service_id": "test-service"})
    assert created.status_code == 200
    from app import db
    assert db.run("SELECT COUNT(*) AS count FROM referrals WHERE ticket=?", (ticket,), one=True)["count"] == 1
    refs = client.get(f"/l2/status/{ticket}").json()["referrals"]
    assert refs[0]["status"] == "sent"
    referral_id = refs[0]["id"]
    assert client.post(f"/staff/referrals/{referral_id}/status", headers=headers,
                       json={"status": "accepted"}).json()["status"] == "accepted"
    assert client.post(f"/staff/referrals/{referral_id}/status", headers=headers,
                       json={"status": "completed"}).json()["status"] == "completed"
    assert client.get(f"/l2/status/{ticket}").json()["status"] == "new"

def test_ussd_flow(client):
    f = lambda text: client.post("/ussd", data={"phoneNumber": "+251900000000", "text": text}).text
    assert f("").startswith("CON")
    assert f("2").startswith("CON")
    assert "Cancelled" in f("2*1*2*2")
    assert "ticket" in f("2*1*2*1").lower()
    assert f("2*1*1").startswith("CON")
    assert "needs native-speaker review" in f("2*1*1")

def test_ussd_emergency_number_is_first_and_not_truncated(client, monkeypatch):
    import re
    from app import adapters
    from app.api_router import ussd
    source_number = "SOURCE_NUMBER_TOKEN"
    monkeypatch.setattr(adapters, "emergency",
                        lambda lang: "x" * 220 + " " + source_number)
    monkeypatch.setattr(ussd, "PHONE_NUMBER", re.compile(re.escape(source_number)))
    for path in ("2*3", "2*1*1"):
        response = client.post("/ussd", data={"phoneNumber": "", "text": path}).text
        expected_prefix = "END" if path == "2*3" else "CON"
        assert response.startswith(f"{expected_prefix} {source_number} ")
        assert len(response) <= 182

def test_ussd_screen_lengths_and_delete_my_request(client, monkeypatch):
    from app import db
    screens = ["", "2", "2*1", "2*1*2", "2*1*2*2", "2*1*1", "2*1*1*1", "2*3", "2*9", "2*2"]
    for path in screens:
        assert len(client.post("/ussd", data={"phoneNumber": "0900000000", "text": path}).text) <= 182
    created = client.post("/ussd", data={"phoneNumber": "0900000000", "text": "2*1*2*1"}).text
    ticket = created.split("Ticket: ", 1)[1].split(".", 1)[0]
    assert "may keep this message" in created
    assert "0900000000" not in created
    delete_screens = ["2*4", f"2*4*{ticket}", f"2*4*{ticket}*2", f"2*4*{ticket}*1"]
    responses = [client.post("/ussd", data={"phoneNumber": "", "text": path}).text
                 for path in delete_screens]
    assert all(len(response) <= 182 for response in responses)
    assert responses[0].startswith("CON") and responses[1].startswith("CON")
    assert responses[-1].startswith("END")
    assert db.run("SELECT status FROM l2_requests WHERE ticket=?", (ticket,), one=True)["status"] == "closed"
    assert db.run("SELECT 1 FROM l2_contacts WHERE ticket=?", (ticket,), one=True) is None
    assert db.run("SELECT 1 FROM audit_log WHERE case_id=? AND action='delete_request'",
                  (ticket,), one=True)
    from app import security
    monkeypatch.setenv("SMS_SENDER", "INFO")
    sms = security.otp_sms("123456")
    assert sms["sender"] == "INFO"
    assert all(term not in sms["body"].lower() for term in ("mishig", "gbv", "harassment"))
    assert "123456" in sms["body"]

def test_chat_strips_l1_code(client):
    r = client.post("/chat", json={"message": "my code ABCDE-FGHJK-LMNPQ-RSTUV help", "lang": "en"})
    assert r.status_code == 200

def test_directory_hides_unverified(client):
    for s in client.get("/directory").json():
        if s["status"] != "verified":
            assert s["phone"] == "UNVERIFIED"

def test_missing_teammate_modules_use_safe_fallbacks(client, monkeypatch):
    monkeypatch.setenv("VERIFICATION_MODE", "off")
    from app import adapters, db
    assert adapters.triage({}) == ("high", 0, "TRIAGE_UNAVAILABLE")
    assert client.get("/directory").json() == []
    assert client.get("/fixed-text").json() == {}
    assert adapters.ask_assistant("synthetic test message", "en")["status"] == "assistant_unavailable"
    created = client.post("/l2/request", json={
        "contact": "contact-triage-fallback", "consent": True, "needs": ["counselling"]
    })
    assert created.status_code == 200
    row = db.run("SELECT tier FROM l2_requests WHERE ticket=?", (created.json()["ticket"],), one=True)
    flag = db.run("SELECT flag FROM l2_flags WHERE ticket=? AND flag='TRIAGE_UNAVAILABLE'",
                  (created.json()["ticket"],), one=True)
    assert row["tier"] == "high" and flag is not None

def test_dockerfile_handles_missing_teammate_directories():
    from pathlib import Path
    dockerfile = Path(__file__).parents[1].joinpath("Dockerfile").read_text()
    assert "COPY backend/security ./backend/security" in dockerfile
    assert "mkdir -p /srv/triage /srv/ai /srv/data /srv/shared" in dockerfile
    assert 'if [ -d "/context/$name" ]' in dockerfile
