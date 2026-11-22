"""Bounded async Chroma calls. Only our application supplies embedding vectors."""

import asyncio
import math
from collections.abc import Sequence
from contextlib import suppress
from typing import Protocol
from uuid import UUID

import chromadb
from chromadb.api import AsyncClientAPI
from chromadb.config import Settings
from chromadb.errors import NotFoundError

from sourcethread.indexing.jobs import Document, Job

Vector = tuple[float, ...]


class VectorStore(Protocol):
    async def create(self, job: Job) -> None: ...
    async def reuse(self, job: Job, batch: tuple[Document, ...]) -> dict[UUID, Vector]: ...
    async def write(
        self, job: Job, batch: tuple[Document, ...], vectors: tuple[Vector, ...]
    ) -> None: ...
    async def count(self, generation: UUID) -> int: ...
    async def delete(self, generation: UUID) -> None: ...


def name(generation: UUID) -> str:
    return "st-" + generation.hex


def valid(vector: Vector, dimensions: int) -> bool:
    return (
        len(vector) == dimensions
        and all(math.isfinite(value) for value in vector)
        and any(value != 0 for value in vector)
    )


class ChromaStore:
    def __init__(self, client: AsyncClientAPI) -> None:
        self.client = client

    @classmethod
    async def connect(cls, port: int) -> "ChromaStore":
        async with asyncio.timeout(30):
            client = await chromadb.AsyncHttpClient(
                host="127.0.0.1",
                port=port,
                settings=Settings(anonymized_telemetry=False),
            )
        return cls(client)

    async def create(self, job: Job) -> None:
        async with asyncio.timeout(30):
            await self.client.create_collection(
                name(job.id),
                embedding_function=None,
                configuration={"hnsw": {"space": "cosine"}},
                metadata={
                    "owner_id": str(job.owner_id),
                    "collection_id": str(job.collection_id),
                    "configuration_hash": job.configuration.fingerprint,
                },
            )

    async def reuse(self, job: Job, batch: tuple[Document, ...]) -> dict[UUID, Vector]:
        if job.previous is None:
            return {}
        async with asyncio.timeout(30):
            try:
                collection = await self.client.get_collection(
                    name(job.previous), embedding_function=None
                )
            except NotFoundError:
                return {}
            metadata = collection.metadata or {}
            if (
                metadata.get("configuration_hash") != job.configuration.fingerprint
                or metadata.get("owner_id") != str(job.owner_id)
                or metadata.get("collection_id") != str(job.collection_id)
            ):
                raise ValueError("Incompatible vector snapshot")
            result = await collection.get(
                ids=[str(p.id) for p in batch], include=["embeddings", "metadatas"]
            )
        embeddings, metadatas = result["embeddings"], result["metadatas"]
        if embeddings is None or metadatas is None:
            return {}
        expected = {str(p.id): p for p in batch}
        reused: dict[UUID, Vector] = {}
        for key, raw, meta in zip(result["ids"], embeddings, metadatas, strict=True):
            passage = expected.get(key)
            vector = tuple(float(value) for value in raw)
            if (
                passage is not None
                and meta is not None
                and meta.get("source_id") == str(passage.source_id)
                and meta.get("checksum") == passage.checksum
                and valid(vector, job.configuration.dimensions)
            ):
                reused[passage.id] = vector
        return reused

    async def write(
        self, job: Job, batch: tuple[Document, ...], vectors: tuple[Vector, ...]
    ) -> None:
        async with asyncio.timeout(30):
            collection = await self.client.get_collection(name(job.id), embedding_function=None)
            embeddings: list[Sequence[float] | Sequence[int]] = [list(v) for v in vectors]
            await collection.upsert(
                ids=[str(p.id) for p in batch],
                embeddings=embeddings,
                metadatas=[{"source_id": str(p.source_id), "checksum": p.checksum} for p in batch],
            )

    async def count(self, generation: UUID) -> int:
        async with asyncio.timeout(30):
            collection = await self.client.get_collection(name(generation), embedding_function=None)
            return await collection.count()

    async def delete(self, generation: UUID) -> None:
        async with asyncio.timeout(30):
            with suppress(NotFoundError):
                await self.client.delete_collection(name(generation))
