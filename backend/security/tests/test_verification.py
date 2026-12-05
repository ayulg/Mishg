import pytest

from security import sessions, verify
from security.db import get_connection
from .conftest import bearer, login
from .test_security import SECRET_TEXT, new_case, raw_db_bytes, share, staff_token, verify_by_code

START = "/api/cases/me/verify/start"
CONFIRM = "/api/cases/me/verify/confirm"
FAYDA = "/api/cases/me/verify/fayda"
SHARE = "/api/cases/me/request-contact"


def start(client, case, channel="phone", address="+251900000123"):
    return client.post(START, json={"channel": channel, "address": address}, headers=bearer(case["token"]))


def test_cannot_share_without_verifying_first(client):
    a = new_case(client); b = new_case(client)
    body = {"contact": "CONTACT_TEST_TOKEN", "consent": True}
    assert client.post(SHARE, json=body, headers=bearer(a["token"])).status_code == 403
    verify_by_code(client, a)
    assert client.post(SHARE, json=body, headers=bearer(a["token"])).status_code == 200
    assert client.post(SHARE, json=body, headers=bearer(b["token"])).status_code == 403   # verification belongs to ONE session only


def test_code_flow_hides_address_and_tells_officer_only_the_method(client, make_staff):
    c = new_case(client)
    addr = "+251900000999"
    share_contact = "CONTACT_TEST_CALLBACK"
    verify_by_code(client, c, "phone", addr)
    assert client.post(SHARE, json={"contact": share_contact, "consent": True}, headers=bearer(c["token"])).status_code == 200
    assert addr.encode() not in raw_db_bytes()                                       # the verified number is never stored
    tok, _, _ = staff_token(client, make_staff, "case_officer")
    assert client.post(f"/api/staff/cases/{c['case_id']}/claim", headers=bearer(tok)).status_code == 200
    got = client.get(f"/api/staff/cases/{c['case_id']}", headers=bearer(tok)).json()
    assert got["verified_via"] == "phone" and got["contact"] == share_contact


def test_wrong_codes_lock_the_challenge_and_old_code_stops_working(client):
    c = new_case(client); h = bearer(c["token"])
    real = start(client, c).json()["demo_code"]
    wrong = "000000" if real != "000000" else "111111"
    codes = [client.post(CONFIRM, json={"code": wrong}, headers=h).status_code for _ in range(5)]
    assert codes == [400, 400, 400, 400, 429]
    assert client.post(CONFIRM, json={"code": real}, headers=h).status_code == 400    # even the right code is dead now
    assert client.post(SHARE, json={"contact": "x y z", "consent": True}, headers=h).status_code == 403


def test_expired_code_is_rejected(client):
    c = new_case(client); h = bearer(c["token"])
    code = start(client, c).json()["demo_code"]
    sess = sessions.get_session(c["token"])
    sessions.update_session(c["token"], otp={**sess["otp"], "expires": 0})
    assert client.post(CONFIRM, json={"code": code}, headers=h).status_code == 400


def test_sends_are_limited_per_session(client):
    c = new_case(client)
    codes = [start(client, c).status_code for _ in range(verify.MAX_SENDS + 1)]
    assert codes == [200] * verify.MAX_SENDS + [429]


def test_bad_addresses_are_rejected(client):
    c = new_case(client)
    assert start(client, c, "phone", "12").status_code == 422
    assert start(client, c, "email", "not-an-email").status_code == 422
    assert start(client, c, "email", "Someone@Example.org").status_code == 200


def test_code_is_not_returned_unless_demo_flag_is_on(client, monkeypatch):
    monkeypatch.setenv("DEMO_SHOW_OTP", "0")
    c = new_case(client)
    assert "demo_code" not in start(client, c).json()


def test_no_provider_configured_fails_closed(client, monkeypatch):
    monkeypatch.setenv("OTP_MODE", "live")
    c = new_case(client)
    assert start(client, c).status_code == 503


def test_verification_events_never_carry_case_ids(client):
    c = new_case(client)
    verify_by_code(client, c)
    conn = get_connection()
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE case_id=? AND action LIKE 'verify%'", (c["case_id"],)).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE action IN ('verify_started','verify_ok')").fetchone()[0] >= 2
    conn.close()


# ---------------- optional Fayda slot ----------------
def test_fayda_is_off_by_default(client):
    c = new_case(client)
    assert client.post(FAYDA, json={"code": "SANDBOX-abc123"}, headers=bearer(c["token"])).status_code == 501


def test_fayda_mock_flow_one_open_request_per_person(client, monkeypatch, make_staff):
    monkeypatch.setenv("FAYDA_MODE", "mock")
    body = {"contact": "CONTACT_TEST_TOKEN", "consent": True}
    a = new_case(client); b = new_case(client)
    assert client.post(FAYDA, json={"code": "not-a-sandbox-code"}, headers=bearer(a["token"])).status_code == 400
    assert client.post(FAYDA, json={"code": "SANDBOX-person77"}, headers=bearer(a["token"])).json()["method"] == "fayda"
    assert client.post(SHARE, json=body, headers=bearer(a["token"])).status_code == 200

    # same (synthetic) person tries a second open request: blocked
    client.post(FAYDA, json={"code": "SANDBOX-person77"}, headers=bearer(b["token"]))
    assert client.post(SHARE, json=body, headers=bearer(b["token"])).status_code == 409
    # a different person is fine
    c = new_case(client)
    client.post(FAYDA, json={"code": "SANDBOX-person88"}, headers=bearer(c["token"]))
    assert client.post(SHARE, json=body, headers=bearer(c["token"])).status_code == 200

    # nothing readable about the person is stored
    assert b"person77" not in raw_db_bytes() and b"synthetic-sub" not in raw_db_bytes()

    # after she withdraws, the person may open a new request
    assert client.post("/api/cases/me/withdraw", headers=bearer(a["token"])).status_code == 200
    assert client.post(SHARE, json=body, headers=bearer(b["token"])).status_code == 200

    tok, _, _ = staff_token(client, make_staff, "case_officer")
    assert client.post(f"/api/staff/cases/{b['case_id']}/claim", headers=bearer(tok)).status_code == 200
    assert client.get(f"/api/staff/cases/{b['case_id']}", headers=bearer(tok)).json()["verified_via"] == "fayda"
