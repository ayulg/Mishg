import base64
import os
import secrets
import tempfile

# Test environment: temporary keys, database and upload folder. Set BEFORE importing the app.
_tmp = tempfile.mkdtemp(prefix="mishig-test-")
for _name in ("MASTER_KEY", "IDENTITY_KEY", "JWT_SECRET"):
    os.environ[_name] = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
os.environ["DATABASE_PATH"] = os.path.join(_tmp, "test.db")
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["OTP_MODE"] = "demo"
os.environ["DEMO_SHOW_OTP"] = "1"   # tests read the code from the response
os.environ["DEMO_MODE"] = "1"
os.environ["CONTACT_KEY"] = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
os.environ.pop("FAYDA_MODE", None)

import pytest
from fastapi.testclient import TestClient

from security import ratelimit, sessions, tokens
from security.db import get_connection
from security.main import app
from security.passwords import hash_secret


@pytest.fixture()
def client():
    ratelimit.reset()
    sessions.clear_all()
    tokens.clear_revoked()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def make_staff():
    def _make(role: str):
        username = f"{role.replace('_', '')}-{secrets.token_hex(3)}"
        password = secrets.token_urlsafe(14)
        conn = get_connection()
        cur = conn.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                           (username, hash_secret(password), role))
        conn.commit()
        user_id = cur.lastrowid
        conn.close()
        return username, password, user_id
    return _make


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def login(client, username, password) -> str:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["token"]
