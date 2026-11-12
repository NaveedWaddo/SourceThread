from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from sourcethread.core import auth
from sourcethread.core.auth_limits import admit
from sourcethread.db.models import Account, Credential, LoginSession
from sourcethread.db.runtime import Database

router = APIRouter(prefix="/api/v1", tags=["account"])
bearer = HTTPBearer(auto_error=False)
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def database(request: Request) -> Database:
    db: Database = request.app.state.database
    return db


DB = Annotated[Database, Depends(database)]


async def session_for_request(db: DB) -> AsyncIterator[AsyncSession]:
    async with db.sessions.begin() as session:
        yield session


Session = Annotated[AsyncSession, Depends(session_for_request, scope="function")]


def session_digest(credentials: HTTPAuthorizationCredentials | None) -> bytes | None:
    if credentials is None or len(credentials.credentials) != 43:
        return None
    return auth.digest(credentials.credentials)


async def account_id(credentials: Bearer, session: Session) -> UUID:
    key = session_digest(credentials)
    if key is not None:
        owner = await session.scalar(
            select(LoginSession.account_id).where(
                LoginSession.token_digest == key,
                LoginSession.expires_at > func.now(),
            )
        )
        if owner is not None:
            return owner
    raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})


Owner = Annotated[UUID, Depends(account_id)]
Username = Annotated[
    str,
    StringConstraints(
        min_length=3,
        max_length=64,
        strip_whitespace=True,
        to_lower=True,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$",
    ),
]
NewPassword = Annotated[SecretStr, Field(min_length=15, max_length=128)]


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Username
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Registration(Login):
    password: NewPassword


class Recovery(Registration):
    recovery_code: Annotated[SecretStr, Field(min_length=43, max_length=43)]


class RecoveryGrant(BaseModel):
    recovery_code: str


class SessionGrant(BaseModel):
    token: str
    expires_in: int


class AccountView(BaseModel):
    id: UUID


def peer(request: Request) -> str:
    return request.client.host if request.client else "local"


@router.post("/auth/register", status_code=201)
async def register(body: Registration, request: Request, db: DB) -> RecoveryGrant:
    await admit(db, "register", body.username, peer(request))
    password_hash = await auth.hash_password(body.password.get_secret_value())
    code = auth.new_secret()
    async with db.sessions.begin() as session:
        account = Account()
        session.add(account)
        await session.flush()
        created = await session.scalar(
            insert(Credential)
            .values(
                username=body.username,
                account_id=account.id,
                password_hash=password_hash,
                recovery_digest=auth.digest(code),
            )
            .on_conflict_do_nothing(index_elements=[Credential.username])
            .returning(Credential.account_id)
        )
        if created is None:
            raise HTTPException(409, "Choose another username.")
    return RecoveryGrant(recovery_code=code)


@router.post("/auth/login")
async def login(body: Login, request: Request, db: DB, credentials: Bearer) -> SessionGrant:
    await admit(db, "login", body.username, peer(request))
    async with db.sessions() as session:
        encoded = await session.scalar(
            select(Credential.password_hash).where(Credential.username == body.username)
        )
    verified = await auth.password_matches(
        encoded or auth.dummy_hash, body.password.get_secret_value()
    )
    denied = HTTPException(401, "Invalid username or password.")
    if not verified or encoded is None:
        raise denied
    token = auth.new_secret()
    now = datetime.now(UTC)
    async with db.sessions.begin() as session:
        # Serialize with recovery so an old password cannot issue a session after a reset.
        owner = await session.scalar(
            select(Credential.account_id)
            .where(
                Credential.username == body.username,
                Credential.password_hash == encoded,
            )
            .with_for_update()
        )
        if owner is None:
            raise denied
        await session.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
        previous = session_digest(credentials)
        if previous is not None:
            await session.execute(delete(LoginSession).where(LoginSession.token_digest == previous))
        session.add(
            LoginSession(
                token_digest=auth.digest(token),
                account_id=owner,
                expires_at=now + auth.SESSION_LIFETIME,
            )
        )
    return SessionGrant(token=token, expires_in=int(auth.SESSION_LIFETIME.total_seconds()))


@router.post("/auth/logout", status_code=204)
async def logout(credentials: Bearer, session: Session) -> Response:
    key = session_digest(credentials)
    if key is not None:
        await session.execute(delete(LoginSession).where(LoginSession.token_digest == key))
    return Response(status_code=204)


@router.post("/auth/recover")
async def recover(body: Recovery, request: Request, db: DB) -> RecoveryGrant:
    await admit(db, "recover", body.username, peer(request))
    old_digest = auth.digest(body.recovery_code.get_secret_value())
    matches = (Credential.username == body.username, Credential.recovery_digest == old_digest)
    denied = HTTPException(401, "Invalid username or recovery code.")
    async with db.sessions() as session:
        if await session.scalar(select(Credential.account_id).where(*matches)) is None:
            raise denied
    encoded = await auth.hash_password(body.password.get_secret_value())
    replacement = auth.new_secret()
    async with db.sessions.begin() as session:
        owner = await session.scalar(
            update(Credential)
            .where(*matches)
            .values(
                password_hash=encoded,
                recovery_digest=auth.digest(replacement),
            )
            .returning(Credential.account_id)
        )
        if owner is None:
            raise denied
        await session.execute(delete(LoginSession).where(LoginSession.account_id == owner))
    return RecoveryGrant(recovery_code=replacement)


@router.get("/me")
async def me(owner: Owner) -> AccountView:
    return AccountView(id=owner)
