"""Search only the server-selected Chroma generation and its permitted passage IDs."""

import asyncio
import math
from collections.abc import Sequence
from uuid import UUID

from chromadb.api.models.AsyncCollection import AsyncCollection
from chromadb.errors import ChromaError

from sourcethread.indexing.vectors import ChromaStore, Vector, name
from sourcethread.retrieval.contracts import RetrievalError, Snapshot


class ChromaSearch:
    def __init__(self, collection: AsyncCollection, snapshot: Snapshot) -> None:
        self.collection = collection
        self.snapshot = snapshot

    @classmethod
    async def prepare(cls, store: ChromaStore, snapshot: Snapshot) -> "ChromaSearch":
        try:
            async with asyncio.timeout(30):
                collection = await store.client.get_collection(
                    name(snapshot.id), embedding_function=None
                )
                meta = collection.metadata or {}
                if (
                    meta.get("owner_id") != str(snapshot.owner_id)
                    or meta.get("collection_id") != str(snapshot.collection_id)
                    or meta.get("configuration_hash") != snapshot.configuration.fingerprint
                    or await collection.count() != len(snapshot.lexical.documents)
                ):
                    raise RetrievalError("vector_index_invalid")
        except (ChromaError, TimeoutError, ValueError):
            raise RetrievalError("vector_index_unavailable") from None
        return cls(collection, snapshot)

    async def search(self, vector: Vector, limit: int) -> list[UUID]:
        permitted = self.snapshot.lexical.documents
        try:
            async with asyncio.timeout(30):
                vectors: list[Sequence[float] | Sequence[int]] = [list(vector)]
                result = await self.collection.query(
                    query_embeddings=vectors,
                    ids=list(permitted),
                    n_results=min(limit, len(permitted)),
                    include=["distances"],
                )
            ids, distances = result["ids"], result["distances"]
            if (
                len(ids) != 1
                or distances is None
                or len(distances) != 1
                or len(ids[0]) != len(distances[0])
            ):
                raise ValueError("Invalid vector results")
            if any(key not in permitted for key in ids[0]) or any(
                not math.isfinite(d) for d in distances[0]
            ):
                raise ValueError("Invalid candidates")
            ordered = sorted(
                zip(ids[0], distances[0], strict=True), key=lambda item: (item[1], item[0])
            )
            return [UUID(key) for key, _ in ordered]
        except (ChromaError, TimeoutError, ValueError):
            raise RetrievalError("vector_search_failed") from None
