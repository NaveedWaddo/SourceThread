"""Shared fixed-window limits for credential submissions across API processes."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from sourcethread.core.auth import digest
from sourcethread.db.models import AuthWindow
from sourcethread.db.runtime import Database


async def admit(database: Database, operation: str, username: str, peer: str) -> None:
    now = datetime.now(UTC)
    window = timedelta(minutes=5)
    # The peer is the actual connecting server. A Next deployment may share this allowance.
    limits = [(f"peer/{peer}", 300), (f"{operation}/{username}", 10)]
    async with database.sessions.begin() as session:
        await session.execute(delete(AuthWindow).where(AuthWindow.expires_at <= now))
        for key, maximum in limits:
            stmt = insert(AuthWindow).values(key=digest(key), attempts=1, expires_at=now + window)
            result = await session.scalar(
                stmt.on_conflict_do_update(
                    index_elements=[AuthWindow.key],
                    set_={"attempts": AuthWindow.attempts + 1},
                    where=AuthWindow.attempts < maximum,
                ).returning(AuthWindow.attempts)
            )
            if result is None:
                raise HTTPException(429, "Try again later.", headers={"Retry-After": "300"})
