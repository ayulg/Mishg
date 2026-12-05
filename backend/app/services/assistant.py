"""Main coordinator: language -> safety -> approved retrieval -> provider/fallback."""
from app.data_loader import load_messages
from app.models.schemas import ChatResponse, SourceInfo
from app.services import provider, retrieval, safety
from app.services.language import resolve_language

def _msg(key: str, language: str) -> tuple[str, str]:
    table = load_messages()[key]
    translated = table.get(language, "")
    if translated and not any(marker in translated.upper()
        for marker in ("PLACEHOLDER", "NOT REVIEWED", "NOT VERIFIED")):
        return translated, language
    return table["en"], "en"

def _response(answer: str, requested_language: str, answer_language: str, **kw):
    disclaimer, _ = _msg("disclaimer", requested_language)
    return ChatResponse(answer=answer, language=requested_language,
        answer_language=answer_language, disclaimer=disclaimer, **kw)

def answer_question(message: str, requested_language=None) -> ChatResponse:
    language = resolve_language(message, requested_language)
    if safety.is_urgent(message, language):
        answer, answer_language = _msg("urgent", language)
        return _response(answer, language, answer_language, grounded=False,
            safety_flag=True, retrieval_method="safety_rule")
    if safety.asks_private_case(message):
        answer, answer_language = _msg("private_case", language)
        return _response(answer, language, answer_language, grounded=False,
            retrieval_method="private_case_guard")
    records, retrieval_method = retrieval.retrieve_with_method(message, language)
    if not records:
        answer, answer_language = _msg("no_info", language)
        return _response(answer, language, answer_language, grounded=False,
            retrieval_method="no_match")
    sources = [SourceInfo(id=r["id"], topic=r["topic"],
        source_name=r.get("source_name", ""), source_url=r.get("source_url", ""))
        for r in records]
    generated = provider.generate(message, language, records)
    if generated:
        return _response(generated, language, language, grounded=True,
            sources=sources, used_ai_provider=True,
            retrieval_method=retrieval_method)
    fallback = "\\n\\n".join(r["answer"] for r in records)
    return _response(fallback, language, language, grounded=True,
        sources=sources, retrieval_method="approved_fallback")
