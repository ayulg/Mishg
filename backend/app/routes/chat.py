from fastapi import APIRouter

from app.models.schemas import ChatRequest, ChatResponse
from app.services.assistant import answer_question

router = APIRouter(prefix="/api")


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    # Conversations are NOT stored or logged.
    return answer_question(req.message, req.language)
