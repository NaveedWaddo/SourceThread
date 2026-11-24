"""Equal-weight reciprocal rank fusion with reproducible tie breaking."""

from dataclasses import dataclass
from uuid import UUID

RRF_CONSTANT = 60
CANDIDATES_PER_SEARCH = 20
MAX_EVIDENCE = 6
MAX_EVIDENCE_CHARS = 8000


@dataclass(frozen=True)
class Ranked:
    id: UUID
    score: float
    dense_rank: int | None
    lexical_rank: int | None


def fuse(dense: list[UUID], lexical: list[UUID]) -> list[Ranked]:
    # Deduplicate within each list so repeated IDs cannot earn extra votes.
    dense_ranks = {key: rank for rank, key in enumerate(dict.fromkeys(dense), 1)}
    lexical_ranks = {key: rank for rank, key in enumerate(dict.fromkeys(lexical), 1)}
    fused = []
    for key in dense_ranks.keys() | lexical_ranks.keys():
        ranks = (dense_ranks.get(key), lexical_ranks.get(key))
        score = sum(1 / (RRF_CONSTANT + rank) for rank in ranks if rank is not None)
        fused.append(Ranked(key, score, *ranks))
    return sorted(fused, key=lambda item: (-item.score, str(item.id)))
