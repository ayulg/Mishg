from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_triage_config_returns_six_questions():
    response = client.get("/api/triage/config?language=en")
    assert response.status_code == 200
    assert len(response.json()["questions"]) == 6


def test_triage_config_supports_amharic():
    response = client.get("/api/triage/config?language=am")
    assert response.status_code == 200
    assert response.json()["language"] == "am"


def test_unsafe_answer_returns_level_one():
    response = client.post(
        "/api/triage/evaluate",
        json={"answers": {"q1_safe": "no"}, "language": "en"}
    )
    assert response.status_code == 200
    assert response.json()["level"] == 1
    assert "emergency" in response.json()["show"]


def test_ongoing_situation_returns_level_two():
    response = client.post(
        "/api/triage/evaluate",
        json={"answers": {"q3_when": "ongoing"}, "language": "en"}
    )
    assert response.status_code == 200
    assert response.json()["level"] == 2


def test_invalid_answer_is_rejected():
    response = client.post(
        "/api/triage/evaluate",
        json={"answers": {"q1_safe": "invalid"}, "language": "en"}
    )
    assert response.status_code == 422


def test_fixed_text_does_not_publish_unverified_hotlines():
    response = client.get("/api/triage/fixed-text?language=en")
    assert response.status_code == 200

    data = response.json()
    assert data["hotline_numbers_published"] is False
    assert data["consent_text_published"] is False
