"""Focused retrieval ownership/version checks inside the existing disposable fixture."""

from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import create_async_engine

from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.indexing.config import Profile
from sourcethread.indexing.vectors import ChromaStore
from sourcethread.indexing.worker import Embedder
from sourcethread.retrieval.contracts import Query, RetrievalError, Snapshot
from sourcethread.retrieval.dense import ChromaSearch
from sourcethread.retrieval.ranking import fuse
from sourcethread.retrieval.repository import EvidenceRepository
from sourcethread.retrieval.service import Retriever


async def check_retrieval(
    engine: Engine, store: ChromaStore, embedder: Embedder, config: Profile, collection: UUID
) -> None:
    with engine.connect() as db:
        owner = db.scalar(
            text("SELECT owner_id FROM app.collections WHERE id=:id"), {"id": collection}
        )
    async_engine = create_async_engine(engine.url, connect_args=CONNECT_ARGS, hide_parameters=True)
    repo = EvidenceRepository(async_engine)

    async def prepare(snapshot: Snapshot) -> ChromaSearch:
        return await ChromaSearch.prepare(store, snapshot)

    try:
        snapshot = await repo.snapshot(owner, collection, config)
        result = await Retriever(repo, embedder, config, prepare).retrieve(
            owner, collection, Query(question="beta")
        )
        assert len(result.items) == 2 and result.items[0].filename == "second.txt"
        assert result.items[0].body == "beta evidence" and result.items[0].start_line == 1
        assert result.items[0].lexical_rank == 1
        assert result.generation_id == snapshot.id and result.candidate_count == 2

        for denied_owner, denied_config, expected in (
            (uuid4(), config, "collection_not_found"),
            (owner, Profile("different", 2, "b" * 64), "index_incompatible_rebuild_required"),
        ):
            try:
                await repo.snapshot(denied_owner, collection, denied_config)
                raise AssertionError("Unauthorized or incompatible snapshot admitted")
            except RetrievalError as error:
                assert error.code == expected

        # An index-ID injection cannot fetch another source's content from PostgreSQL.
        try:
            await repo.resolve(snapshot, fuse([uuid4()], []))
            raise AssertionError("Unknown passage returned")
        except RetrievalError as error:
            assert error.code == "evidence_changed_retry_required"

        # Emulate the committed state change that source refresh/deletion performs.
        with engine.begin() as db:
            db.execute(
                text(
                    "UPDATE app.collection_indexes SET status='queued', revision=revision+1 "
                    "WHERE collection_id=:id"
                ),
                {"id": collection},
            )
        try:
            await repo.resolve(snapshot, [])
            raise AssertionError("Stale snapshot returned")
        except RetrievalError as error:
            assert error.code == "index_changed_retry_required"
        try:
            await repo.snapshot(owner, collection, config)
            raise AssertionError("Queued index admitted")
        except RetrievalError as error:
            assert error.code == "index_not_ready"
        finally:
            # Restore ONLY this synthetic fixture so subsequent indexing checks can continue.
            with engine.begin() as db:
                db.execute(
                    text(
                        "UPDATE app.collection_indexes SET status='ready', revision=:revision "
                        "WHERE collection_id=:id"
                    ),
                    {"id": collection, "revision": snapshot.revision},
                )
        print("[retrieval] Owned Chroma/BM25 fusion, citations and stale-version rejection passed.")
    finally:
        await async_engine.dispose()
