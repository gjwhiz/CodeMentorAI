from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from hashlib import sha256
from hmac import digest
from secrets import token_urlsafe
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

from codementorai.auth.models import RefreshSession, utc_now
from codementorai.config import Settings

ALGORITHM = "HS256"
ISSUER = "codementorai"
AUDIENCE = "codementorai-api"
ACCESS_LIFETIME = timedelta(minutes=15)
SESSION_LIFETIME = timedelta(days=7)
PASSWORDS = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)


@dataclass(frozen=True)
class Identity:
    user_id: UUID
    session_id: UUID


def hash_password(value: str) -> str:
    return PASSWORDS.hash(value)


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return hash_password(token_urlsafe(32))


def verify_password(value: str, encoded: str) -> bool:
    try:
        return PASSWORDS.verify(encoded, value)
    except (VerificationError, InvalidHashError):
        return False


def access_token(settings: Settings, session: RefreshSession) -> tuple[str, int]:
    now = utc_now()
    expiry = min(now + ACCESS_LIFETIME, session.expires_at)
    claims = {
        "sub": str(session.user_id),
        "sid": str(session.id),
        "jti": str(uuid4()),
        "iat": now,
        "exp": expiry,
        "iss": ISSUER,
        "aud": AUDIENCE,
    }
    token = jwt.encode(claims, settings.signing_key, algorithm=ALGORITHM)
    return token, max(0, int(expiry.timestamp()) - int(now.timestamp()))


def decode_access(settings: Settings, token: str) -> Identity | None:
    try:
        claims = jwt.decode(
            token, settings.signing_key, algorithms=[ALGORITHM], issuer=ISSUER, audience=AUDIENCE,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "sid", "jti"]},
        )
        return Identity(UUID(claims["sub"]), UUID(claims["sid"]))
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        return None


def token_hash(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def limit_key(settings: Settings, scope: str, value: str) -> str:
    return digest(settings.signing_key, f"auth-limit:{scope}:{value}".encode(), "sha256").hex()
