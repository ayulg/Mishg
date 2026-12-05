from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "am", "om"]

class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(..., min_length=1, max_length=1000)
    language: Optional[Language] = None

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot contain only whitespace.")
        if any(ord(char) < 32 and char not in "\\n\\t" for char in value):
            raise ValueError("Message contains unsupported control characters.")
        return value

class SourceInfo(BaseModel):
    id: str
    topic: str
    source_name: str
    source_url: str

class ChatResponse(BaseModel):
    answer: str
    language: Language
    answer_language: Language
    grounded: bool
    sources: List[SourceInfo] = Field(default_factory=list)
    safety_flag: bool = False
    used_ai_provider: bool = False
    retrieval_method: str = "none"
    disclaimer: str
