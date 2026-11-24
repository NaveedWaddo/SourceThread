"""Private retrieval inputs and citation-ready outputs; scores are not confidence."""

from dataclasses import dataclass, field
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from sourcethread.indexing.config import Profile
from sourcethread.indexing.lexical import LexicalIndex


class RetrievalError(RuntimeError):
    """Stable, safe diagnostic; never includes provider messages or private text."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=4000, repr=False)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        if (
            len(value.encode()) > 8000
            or not any(c.isalnum() for c in value)
            or any(ord(c) < 32 and c not in "\n\r\t" or ord(c) == 127 for c in value)
        ):
            raise ValueError(
                "Enter a question with letters or numbers and at most 8000 UTF-8 bytes"
            )
        return value


@dataclass(frozen=True)
class Snapshot:
    id: UUID
    collection_id: UUID
    owner_id: UUID
    revision: int
    configuration: Profile
    lexical: LexicalIndex = field(repr=False)


class Evidence(BaseModel):
    passage_id: UUID
    source_id: UUID
    source_sha256: str
    filename: str
    body: str = Field(repr=False)
    ordinal: int
    page_number: int | None
    citation_url: str | None
    start_byte: int
    end_byte: int
    start_line: int
    end_line: int
    rrf_score: float
    dense_rank: int | None
    lexical_rank: int | None


class RetrievalResult(BaseModel):
    generation_id: UUID
    revision: int
    embedding_model: str
    embedding_input_tokens: int | None
    duration_ms: float
    candidate_count: int
    items: list[Evidence]
