import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import provider, retrieval

client = TestClient(app)

# Synthetic approved records used only inside tests.
SYNTHETIC = [
    {
        "id": "test_en", "topic": "test_topic", "language": "en",
        "question": "How do I find test support information?",
        "answer": "Synthetic approved answer.",
        "keywords": ["support", "information"],
        "source_name": "Synthetic", "source_url": "none", "approved": True,
    },
    {
        "id": "test_om", "topic": "test_topic", "language": "om",
        "question": "Odeeffannoo deeggarsaa",
        "answer": "Deebii namoota.",
        "keywords": ["deeggarsa", "odeeffannoo"],
        "source_name": "Synthetic", "source_url": "none", "approved": True,
    },
]


@pytest.fixture
def approved(monkeypatch):
    monkeypatch.setattr(retrieval, "load_knowledge", lambda: SYNTHETIC)
    monkeypatch.setattr(provider, "is_configured", lambda: False)


def post(message, language=None):
    body = {"message": message}
    if language:
        body["language"] = language
    return client.post("/api/chat", json=body)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_unapproved_entries_are_not_used():
    r = post("How can I find information about reporting and support?", "en")
    assert r.status_code == 200
    data = r.json()
    assert data["grounded"] is False
    assert data["sources"] == []
    assert "do not have verified information" in data["answer"]


def test_empty_message_rejected():
    assert post("").status_code == 422


def test_invalid_language_rejected():
    assert post("hello", "fr").status_code == 422


def test_approved_answer_english(approved):
    data = post("support information please", "en").json()
    assert data["grounded"] is True
    assert data["answer"] == "Synthetic approved answer."
    assert data["sources"][0]["id"] == "test_en"
    assert data["used_ai_provider"] is False


def test_approved_answer_afaan_oromo(approved):
    data = post("odeeffannoo deeggarsa", "om").json()
    assert data["grounded"] is True
    assert data["language"] == "om"


def test_language_filter(approved):
    # English record must not be returned for an Afaan Oromo request.
    data = post("support information", "om").json()
    assert data["grounded"] is False


def test_amharic_script_detected():
    from app.services.language import has_ethiopic

    assert has_ethiopic("\u1230\u120b\u121d") is True


def test_urgent_message_flagged():
    data = post("I am in danger right now", "en").json()
    assert data["safety_flag"] is True
    assert data["grounded"] is False
    assert "not an emergency service" in data["answer"]


def test_private_case_refused():
    data = post("What is the status of my case?", "en").json()
    assert "cannot access" in data["answer"]
    assert data["grounded"] is False


def test_provider_failure_falls_back(approved, monkeypatch):
    monkeypatch.setattr(provider, "is_configured", lambda: True)
    monkeypatch.setenv("AI_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("AI_API_KEY", "x")
    monkeypatch.setenv("AI_MODEL", "x")
    data = post("support information", "en").json()
    assert data["used_ai_provider"] is False
    assert data["answer"] == "Synthetic approved answer."


def test_disclaimer_always_present():
    assert post("hello there", "en").json()["disclaimer"]
