"""Answer contracts: structured paragraphs with application-resolved citations."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

WORKFLOW = "cited-answer-v1"


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=4000)
    citations: list[str] = Field(min_length=1, max_length=6)


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["answered", "insufficient_evidence"]
    parts: list[Part] = Field(max_length=12)

    @model_validator(mode="after")
    def consistent(self) -> "Answer":
        if (self.outcome == "answered") != bool(self.parts):
            raise ValueError("Answered output needs cited paragraphs; abstention has no paragraphs")
        if sum(len(part.text) for part in self.parts) > 16000:
            raise ValueError("Answer too long")
        return self


class Reference(BaseModel):
    passage_id: UUID
    source_id: UUID
    source_sha256: str


class Citation(Reference):
    label: str
    filename: str
    body: str
    page_number: int | None
    citation_url: str | None
    start_line: int
    end_line: int


def validate_answer(raw: str, labels: set[str]) -> Answer:
    answer = Answer.model_validate_json(raw)
    if any(label not in labels for part in answer.parts for label in part.citations):
        raise ValueError("Unknown citation")
    return answer
