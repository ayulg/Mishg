from typing import Dict, Literal

from pydantic import BaseModel, ConfigDict, Field

Language = Literal["en", "am", "om"]


class TriageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: Dict[str, str] = Field(default_factory=dict)
    language: Language = "en"
