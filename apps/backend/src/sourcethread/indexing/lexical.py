"""Small persisted BM25 snapshot; its tokenizer is part of the index format."""

import math
import re
from collections import Counter
from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict

FORMAT = "bm25-unicode-v1"


def terms(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


class LexicalIndex(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: str = FORMAT
    documents: dict[str, dict[str, int]]
    frequencies: dict[str, int]
    lengths: dict[str, int]
    average_length: float

    @classmethod
    def build(cls, passages: Iterable[tuple[str, str]]) -> "LexicalIndex":
        documents = {key: dict(Counter(terms(body))) for key, body in passages}
        lengths = {key: sum(counts.values()) for key, counts in documents.items()}
        frequencies = Counter(term for counts in documents.values() for term in counts)
        return cls(
            documents=documents,
            frequencies=dict(frequencies),
            lengths=lengths,
            average_length=sum(lengths.values()) / max(len(lengths), 1),
        )

    def search(self, query: str, limit: int = 20) -> list[tuple[str, float]]:
        if self.format != FORMAT:
            raise ValueError("Unsupported lexical index format")
        if self.average_length == 0 or limit <= 0:
            return []
        scores: dict[str, float] = {}
        for term in set(terms(query)):
            frequency = self.frequencies.get(term, 0)
            if not frequency:
                continue
            idf = math.log(1 + (len(self.documents) - frequency + 0.5) / (frequency + 0.5))
            for key, counts in self.documents.items():
                tf = counts.get(term, 0)
                if tf:
                    denominator = tf + 1.2 * (0.25 + 0.75 * self.lengths[key] / self.average_length)
                    scores[key] = scores.get(key, 0) + idf * tf * 2.2 / denominator
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:limit]
