from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .. import adapters
from ..security import rate_limit

router = APIRouter(tags=["public"])

@router.get("/fixed-text")
def fixed_text():
    return adapters.fixed_text()

@router.get("/directory")
def directory(type: str | None = None, region: str | None = None):
    return adapters.directory(type, region)

class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    lang: Literal["am", "en", "om"] | None = None

@router.post("/chat", dependencies=[Depends(rate_limit(30, 600))])
def chat(b: ChatBody):
    """Only message + lang go to the assistant. No L1/L2 data is reachable from here."""
    return adapters.ask_assistant(b.message, b.lang)
