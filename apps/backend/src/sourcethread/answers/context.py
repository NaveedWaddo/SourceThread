"""Bounded, freshly authorized conversation context; never a source of evidence."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from sourcethread.answers.contracts import Answer
from sourcethread.answers.evidence import resolve
from sourcethread.answers.failures import AnswerFailure
from sourcethread.answers.jobs import Execution, Job
from sourcethread.retrieval.contracts import RetrievalError


async def current_memory(db: AsyncConnection, job: Job) -> list[dict[str, str]]:
    """One owner-scoped snapshot, just before final generation. Older jobs default to off."""
    revision = job.execution.memory_revision
    if revision is None:
        return []
    rows = await db.execute(
        text("""
        SELECT n.kind, n.body FROM app.memory_notes n
        JOIN app.accounts a ON a.id=n.owner_id
        JOIN app.question_runs q ON q.owner_id=a.id
        WHERE q.id=:run AND q.owner_id=:owner AND q.collection_id=:collection
          AND q.status='running' AND q.lease_id=:lease AND q.lease_until>clock_timestamp()
          AND a.memory_enabled AND a.memory_revision=:revision
        ORDER BY n.id FOR SHARE OF a
    """),
        {
            "run": job.id,
            "owner": job.owner_id,
            "collection": job.collection_id,
            "lease": job.lease,
            "revision": revision,
        },
    )
    return [{"kind": row.kind, "body": row.body} for row in rows]


async def check_memory_at_publication(db: AsyncConnection, job: Job) -> None:
    if not job.execution.memory_used:
        return
    # Serialize publication with consent changes, including on recovery of a saved result.
    valid = await db.scalar(
        text("""
        SELECT 1 FROM app.accounts WHERE id=:owner AND memory_enabled
          AND memory_revision=:revision FOR SHARE
    """),
        {"owner": job.owner_id, "revision": job.execution.memory_revision},
    )
    if valid is None:
        raise AnswerFailure("memory_changed")


async def recent_context(
    db: AsyncConnection, job: Job, *, include_personalized: bool = False
) -> list[dict[str, str]]:
    if not job.execution.context_run_ids:
        return []
    rows = (
        await db.execute(
            text("""
        SELECT previous.question, previous.answer, previous.execution
        FROM app.question_runs previous JOIN app.question_runs current
          ON previous.conversation_id=current.conversation_id
        JOIN app.collections c ON c.id=previous.collection_id
        WHERE current.id=:id AND current.owner_id=:owner AND c.owner_id=:owner
          AND previous.owner_id=:owner AND previous.collection_id=:collection
          AND previous.id < current.id AND previous.status='completed'
          AND previous.id=ANY(CAST(:ids AS uuid[])) ORDER BY previous.id
    """),
            {
                "id": job.id,
                "owner": job.owner_id,
                "collection": job.collection_id,
                "ids": job.execution.context_run_ids,
            },
        )
    ).all()
    turns = []
    for row in rows:
        answer = Answer.model_validate(row.answer)
        if answer.outcome != "answered":
            continue
        saved = Execution.model_validate(row.execution)
        try:
            await resolve(db, job.owner_id, job.collection_id, saved.references)
        except RetrievalError:
            continue
        # A generated reply can echo a note. Keep it out of search and planning, and
        # only reuse it for final generation with the same still-enabled memory.
        allow_answer = not saved.memory_used or (
            include_personalized
            and saved.memory_revision is not None
            and saved.memory_revision == job.execution.memory_revision
        )
        turns.append(
            {
                "question": row.question[:800],
                "answer": "\n".join(part.text for part in answer.parts)[:1200]
                if allow_answer
                else "",
            }
        )
    return turns


def contextual_query(question: str, context: list[dict[str, str]]) -> str:
    """Keep the entire new question; use remaining retrieval budget for the latest turn."""
    if not context:
        return question
    latest = context[-1]
    suffix = "\nPrevious topic: " + latest["question"] + "\nPrevious answer: " + latest["answer"]
    suffix = "".join(c for c in suffix if ord(c) >= 32 and ord(c) != 127 or c in "\n\r\t")
    suffix = suffix[: min(1600, 4000 - len(question))]
    suffix = suffix.encode()[: 8000 - len(question.encode())].decode(errors="ignore")
    return question + suffix
