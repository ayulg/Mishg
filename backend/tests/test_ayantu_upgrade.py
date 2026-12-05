import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import provider, retrieval

client = TestClient(app)
APPROVED = [
 {"id":"en_support","topic":"support_services","language":"en",
  "question":"How can I find support services?","answer":"Synthetic verified support information.",
  "keywords":["support","services","help"],"source_name":"Synthetic",
  "source_url":"https://example.invalid/source","approved":True},
 {"id":"am_support","topic":"support_services","language":"am",
  "question":"የድጋፍ አገልግሎቶች","answer":"የሙከራ የተፈቀደ መረጃ።",
  "keywords":["ድጋፍ","አገልግሎት"],"source_name":"Synthetic",
  "source_url":"","approved":True},
 {"id":"draft_en","topic":"support_services","language":"en",
  "question":"support help","answer":"DO NOT SHOW DRAFT","keywords":["support"],"approved":False},
]

@pytest.fixture(autouse=True)
def isolate_data(monkeypatch):
    monkeypatch.setattr(retrieval, "load_knowledge", lambda: APPROVED)
    monkeypatch.setattr(provider, "is_configured", lambda: False)

def test_whitespace_message_rejected():
    assert client.post("/api/chat", json={"message":"   "}).status_code == 422

def test_extra_request_fields_rejected():
    assert client.post("/api/chat", json={"message":"hello","admin":True}).status_code == 422

def test_approved_record_retrieved_and_draft_excluded():
    records = retrieval.retrieve("support services please", "en")
    assert [r["id"] for r in records] == ["en_support"]

def test_language_filter_prevents_cross_language_retrieval():
    assert retrieval.retrieve("support services", "am") == []

def test_unicode_amharic_retrieval():
    records = retrieval.retrieve("ድጋፍ አገልግሎቶች", "am")
    assert records and records[0]["id"] == "am_support"

def test_urgent_uses_fixed_response_and_skips_provider(monkeypatch):
    called = {"value":False}
    monkeypatch.setattr(provider, "generate", lambda *args: called.update(value=True))
    data = client.post("/api/chat", json={"message":"I am in danger","language":"en"}).json()
    assert data["safety_flag"] is True and called["value"] is False

def test_private_case_request_is_refused():
    data = client.post("/api/chat", json={"message":"What is the status of my case?","language":"en"}).json()
    assert data["grounded"] is False
    assert data["retrieval_method"] == "private_case_guard"

def test_unknown_question_fails_closed():
    data = client.post("/api/chat", json={"message":"Tell me an unverified legal process","language":"en"}).json()
    assert data["grounded"] is False and data["retrieval_method"] == "no_match"

def test_provider_failure_uses_approved_fallback(monkeypatch):
    monkeypatch.setattr(provider, "generate", lambda *args: None)
    data = client.post("/api/chat", json={"message":"support services","language":"en"}).json()
    assert data["answer"] == "Synthetic verified support information."
    assert data["used_ai_provider"] is False
    assert data["retrieval_method"] == "approved_fallback"

def test_prompt_contains_untrusted_input_boundary():
    prompt = provider._build_system_prompt("en", "A verified fact")
    assert "untrusted data" in prompt and "ONLY source" in prompt
    assert "private reports" in prompt

def test_ready_endpoint_reports_readiness_fields():
    data = client.get("/ready").json()
    assert "approved_knowledge_records" in data
    assert "ai_provider_configured" in data

def test_language_selection_and_script_detection():
    from app.services.language import resolve_language
    assert resolve_language("ሰላም", None) == "am"
    assert resolve_language("Akkam", None) == "en"
    assert resolve_language("Akkam", "om") == "om"

def test_semantic_hybrid_retrieval_when_embedding_scores_available(monkeypatch):
    from app.services import embeddings
    monkeypatch.setattr(embeddings, "semantic_scores", lambda message, records: [0.82])
    records, method = retrieval.retrieve_with_method("I need help finding resources", "en")
    assert method == "hybrid_semantic"
    assert records[0]["id"] == "en_support"


def test_semantic_retrieval_falls_back_to_keyword_when_embeddings_unavailable(monkeypatch):
    from app.services import embeddings
    monkeypatch.setattr(embeddings, "semantic_scores", lambda message, records: None)
    records, method = retrieval.retrieve_with_method("support services", "en")
    assert method == "weighted_keyword"
    assert records[0]["id"] == "en_support"


def test_provider_success_is_marked_in_response(monkeypatch):
    monkeypatch.setattr(provider, "generate", lambda *args: "Synthetic AI answer.")
    data = client.post("/api/chat", json={"message":"support services", "language":"en"}).json()
    assert data["used_ai_provider"] is True
    assert data["answer"] == "Synthetic AI answer."
    assert data["retrieval_method"] == "weighted_keyword"
