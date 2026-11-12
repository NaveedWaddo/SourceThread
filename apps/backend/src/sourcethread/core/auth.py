"""Local password hashing and opaque credential generation."""

import hashlib
import secrets
from datetime import timedelta

from anyio import CapacityLimiter, to_thread
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

SESSION_LIFETIME = timedelta(days=7)
hasher = PasswordHasher(memory_cost=65536, time_cost=3, parallelism=1)
# Equalize the password check for an unknown username. Never used as an account credential.
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
hash_limit = CapacityLimiter(2)


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(hasher.hash, password, limiter=hash_limit)


async def password_matches(encoded: str, password: str) -> bool:
    try:
        return await to_thread.run_sync(hasher.verify, encoded, password, limiter=hash_limit)
    except VerifyMismatchError:
        return False
