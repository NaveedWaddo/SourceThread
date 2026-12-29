from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(schema="app")


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("issuer", "subject", name="uq_accounts_identity"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    # Retain historical identity mappings for existing collection owners.
    issuer: Mapped[str | None] = mapped_column(String(512))
    subject: Mapped[str | None] = mapped_column(String(255))
    memory_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    memory_revision: Mapped[UUID | None]


class MemoryNote(Base):
    __tablename__ = "memory_notes"
    __table_args__ = (
        Index("ix_memory_notes_owner_id", "owner_id", "id"),
        CheckConstraint("kind IN ('preference','background')", name="ck_memory_notes_kind"),
        CheckConstraint("length(btrim(body)) > 0", name="ck_memory_notes_body"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("app.accounts.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    body: Mapped[str] = mapped_column(String(240))


class Credential(Base):
    __tablename__ = "credentials"

    username: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("app.accounts.id"), unique=True)
    password_hash: Mapped[str]
    recovery_digest: Mapped[bytes]


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_digest: Mapped[bytes] = mapped_column(primary_key=True)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("app.accounts.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class AuthWindow(Base):
    __tablename__ = "auth_windows"

    key: Mapped[bytes] = mapped_column(primary_key=True)
    attempts: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Collection(Base):
    __tablename__ = "collections"
    __table_args__ = (
        Index("ix_collections_owner_id_id", "owner_id", "id"),
        CheckConstraint("length(btrim(name)) > 0", name="ck_collections_name"),
    )

    # PostgreSQL 18 generates time-ordered IDs for newest-first pagination.
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("app.accounts.id"))
    name: Mapped[str] = mapped_column(String(120))


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("id", "collection_id", "owner_id", name="uq_conversations_scope"),
        Index("ix_conversations_collection_id", "collection_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("app.accounts.id"))
    collection_id: Mapped[UUID] = mapped_column(ForeignKey("app.collections.id"))
    title: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class QuestionRun(Base):
    __tablename__ = "question_runs"
    __table_args__ = (
        UniqueConstraint("owner_id", "idempotency_key", name="uq_question_runs_request"),
        Index("ix_question_runs_owner_day", "owner_id", "quota_day"),
        ForeignKeyConstraint(
            ["conversation_id", "collection_id", "owner_id"],
            [
                "app.conversations.id",
                "app.conversations.collection_id",
                "app.conversations.owner_id",
            ],
            name="fk_question_runs_conversation_scope",
        ),
        Index("ix_question_runs_conversation_id", "conversation_id", "id"),
        Index(
            "uq_question_runs_active_conversation",
            "conversation_id",
            unique=True,
            postgresql_where=text("status IN ('queued','running')"),
        ),
        Index(
            "ix_question_runs_pending",
            "created_at",
            "id",
            postgresql_where=text("status IN ('queued','running')"),
        ),
        CheckConstraint("length(btrim(question)) BETWEEN 1 AND 4000", name="ck_question_runs_text"),
        CheckConstraint(
            "status IN ('accepted','queued','running','completed','failed','cancelled')",
            name="ck_question_runs_status",
        ),
        CheckConstraint(
            "attempts >= 0 AND ((status='running' AND lease_id IS NOT NULL "
            "AND lease_until IS NOT NULL) OR (status<>'running' "
            "AND lease_id IS NULL AND lease_until IS NULL))",
            name="ck_question_runs_lease",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    conversation_id: Mapped[UUID]
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("app.accounts.id"))
    collection_id: Mapped[UUID] = mapped_column(ForeignKey("app.collections.id"))
    idempotency_key: Mapped[UUID]
    question: Mapped[str] = mapped_column(Text)
    quota_day: Mapped[date]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(24), server_default="accepted")
    phase: Mapped[str] = mapped_column(String(24), server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    lease_id: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure: Mapped[str | None] = mapped_column(String(200))
    execution: Mapped[dict[str, object]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    answer: Mapped[dict[str, object] | None] = mapped_column(JSONB)


class SavedReport(Base):
    __tablename__ = "saved_reports"
    __table_args__ = (CheckConstraint("length(btrim(title)) > 0", name="ck_saved_reports_title"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    # The run owns the immutable answer and scope; never retain a second stale copy.
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("app.question_runs.id", ondelete="CASCADE"), unique=True
    )
    title: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("clock_timestamp()")
    )


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "passage_count >= 0 AND (status <> 'ready' OR passage_count > 0) AND "
            "(kind='web' OR status='ready' OR passage_count=0)",
            name="ck_sources_passage_count",
        ),
        Index("ix_sources_collection_id_id", "collection_id", "id"),
        Index(
            "ix_sources_pending", "id", postgresql_where=text("status IN ('queued','processing')")
        ),
        CheckConstraint(
            "attempts >= 0 AND ((status = 'processing' "
            "AND lease_id IS NOT NULL AND lease_until IS NOT NULL) "
            "OR (status IN ('queued','ready','failed') "
            "AND lease_id IS NULL AND lease_until IS NULL))",
            name="ck_sources_job_state",
        ),
        Index(
            "uq_sources_upload",
            "collection_id",
            "filename",
            "sha256",
            unique=True,
            postgresql_where=text("url IS NULL"),
        ),
        UniqueConstraint("collection_id", "url", name="uq_sources_url"),
        CheckConstraint(
            "octet_length(content)=byte_size AND ((kind='text' AND url IS NULL AND byte_size "
            "BETWEEN 1 AND 262144) OR (kind='pdf' AND url IS NULL AND byte_size BETWEEN 1 AND "
            "4194304) OR (kind='web' AND url IS NOT NULL AND byte_size BETWEEN 0 AND 1048576))",
            name="ck_sources_size",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    collection_id: Mapped[UUID] = mapped_column(ForeignKey("app.collections.id"))
    filename: Mapped[str] = mapped_column(String(240))
    kind: Mapped[str] = mapped_column(String(8), server_default="text")
    url: Mapped[str | None] = mapped_column(String(2048))
    citation_url: Mapped[str | None] = mapped_column(String(2048))
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure: Mapped[str | None] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    byte_size: Mapped[int]
    content: Mapped[bytes] = mapped_column(deferred=True)
    status: Mapped[str] = mapped_column(String(24), server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    lease_id: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    passage_count: Mapped[int] = mapped_column(server_default=text("0"))


class SourcePassage(Base):
    __tablename__ = "passages"
    __table_args__ = (
        Index("ix_passages_search_vector", "search_vector", postgresql_using="gin"),
        UniqueConstraint("source_id", "ordinal", name="uq_passages_source_ordinal"),
        CheckConstraint(
            "ordinal >= 1 AND start_byte >= 0 AND end_byte > start_byte "
            "AND start_line >= 1 AND end_line >= start_line",
            name="ck_passages_location",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(ForeignKey("app.sources.id", ondelete="CASCADE"))
    source_sha256: Mapped[str] = mapped_column(String(64))
    extractor: Mapped[str] = mapped_column(String(32))
    ordinal: Mapped[int]
    body: Mapped[str] = mapped_column(Text)
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('simple'::regconfig, body)", persisted=True)
    )
    start_byte: Mapped[int]
    end_byte: Mapped[int]
    start_line: Mapped[int]
    end_line: Mapped[int]
    page_number: Mapped[int | None]


class CollectionIndex(Base):
    __tablename__ = "collection_indexes"
    __table_args__ = (
        CheckConstraint("revision >= 1 AND attempts >= 0", name="ck_collection_indexes_counts"),
        CheckConstraint(
            "(status='processing' AND lease_id IS NOT NULL AND lease_until IS NOT NULL) OR "
            "(status IN ('queued','ready','failed') AND lease_id IS NULL AND lease_until IS NULL)",
            name="ck_collection_indexes_state",
        ),
        CheckConstraint(
            "status <> 'ready' OR (active_generation IS NOT NULL "
            "AND indexed_revision IS NOT NULL AND indexed_revision=revision)",
            name="ck_collection_indexes_ready",
        ),
    )
    collection_id: Mapped[UUID] = mapped_column(
        ForeignKey("app.collections.id", ondelete="CASCADE"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(server_default=text("1"))
    status: Mapped[str] = mapped_column(String(24), server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    lease_id: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active_generation: Mapped[UUID | None]
    indexed_revision: Mapped[int | None]
    failure: Mapped[str | None] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("clock_timestamp()")
    )


class IndexGeneration(Base):
    __tablename__ = "index_generations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('building','ready','garbage')", name="ck_index_generation_state"
        ),
        CheckConstraint("passage_count >= 0", name="ck_index_generation_count"),
        Index("ix_index_generations_collection", "collection_id"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    # Deliberately no cascading FK: keep a cleanup tombstone if its owner is removed.
    collection_id: Mapped[UUID]
    owner_id: Mapped[UUID]
    revision: Mapped[int]
    configuration_hash: Mapped[str] = mapped_column(String(64))
    manifest_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24), server_default="building")
    passage_count: Mapped[int]
    lexical: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("clock_timestamp()")
    )
    last_cleanup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
