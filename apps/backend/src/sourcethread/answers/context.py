"""Bounded, freshly authorized conversation context; never a source of evidence."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from sourcethread.answers.contracts import Answer
from sourcethread.answers.evidence import resolve
from sourcethread.answers.jobs import Execution, Job
from sourcethread.retrieval.contracts import RetrievalError


async def recent_context(db: AsyncConnection, job: Job) -> list[dict[str, str]]:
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
        turns.append(
            {
                "question": row.question[:800],
                "answer": "\n".join(part.text for part in answer.parts)[:1200],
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
