from datetime import datetime, timedelta
from secrets import token_urlsafe
from uuid import UUID

from sqlalchemy import case, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from codementorai.auth.models import AuditEvent, LoginLimit, RefreshSession, RefreshToken, User, utc_now
from codementorai.auth.security import SESSION_LIFETIME, dummy_hash, limit_key, token_hash, verify_password
from codementorai.config import Settings

LOGIN_INTERVAL = timedelta(minutes=5)
IP_LIMIT = 30
EMAIL_LIMIT = 8


def audit(
    db: Session, action: str, *, actor: UUID | None = None, target: UUID | None = None,
    classroom: UUID | None = None,
) -> None:
    db.execute(insert(AuditEvent).values(
        action=action, actor_id=actor, target_id=target, classroom_id=classroom,
    ))


def take_attempt(db: Session, key: str, maximum: int, now: datetime) -> bool:
    expires = now + LOGIN_INTERVAL
    expired = LoginLimit.expires_at <= now
    attempt = pg_insert(LoginLimit).values(key=key, attempts=1, expires_at=expires)
    count = db.scalar(
        attempt.on_conflict_do_update(
            index_elements=[LoginLimit.key],
            set_={
                "attempts": case((expired, 1), else_=func.least(LoginLimit.attempts + 1, maximum + 1)),
                "expires_at": case((expired, expires), else_=LoginLimit.expires_at),
            },
        ).returning(LoginLimit.attempts)
    )
    return count <= maximum


def allow_login(db: Session, settings: Settings, peer: str, email: str) -> bool:
    now = utc_now()
    return take_attempt(db, limit_key(settings, "peer", peer), IP_LIMIT, now) and take_attempt(
        db, limit_key(settings, "email", email), EMAIL_LIMIT, now
    )


def sign_in(db: Session, email: str, password: str) -> tuple[User, RefreshSession, str] | None:
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    valid = verify_password(password, user.password_hash if user is not None else dummy_hash())
    if user is None or not user.is_active or not valid:
        audit(db, "login_failed")
        return None
    now = utc_now()
    session = RefreshSession(user_id=user.id, created_at=now, expires_at=now + SESSION_LIFETIME)
    db.add(session)
    db.flush()
    raw_token = _issue_refresh(db, session)
    audit(db, "login_succeeded", actor=user.id, target=user.id)
    return user, session, raw_token


def _issue_refresh(db: Session, session: RefreshSession) -> str:
    raw_token = token_urlsafe(32)
    db.add(RefreshToken(token_hash=token_hash(raw_token), session_id=session.id))
    return raw_token


def _find_session(db: Session, raw_token: str) -> tuple[User, RefreshSession, RefreshToken] | None:
    if not raw_token or len(raw_token) != 43:
        return None
    hashed = token_hash(raw_token)
    record = db.execute(
        select(RefreshSession.user_id, RefreshSession.id)
        .join(RefreshToken, RefreshToken.session_id == RefreshSession.id)
        .where(RefreshToken.token_hash == hashed)
    ).one_or_none()
    if record is None:
        return None
    # Account mutations and token rotation take the same user lock first.
    user = db.scalar(select(User).where(User.id == record.user_id).with_for_update())
    session = db.get(RefreshSession, record.id)
    token = db.get(RefreshToken, hashed)
    if user is None or session is None or token is None:
        return None
    return user, session, token


def rotate(db: Session, raw_token: str) -> tuple[User, RefreshSession, str] | None:
    found = _find_session(db, raw_token)
    if found is None:
        return None
    user, session, token = found
    now = utc_now()
    if not user.is_active or session.revoked_at is not None or session.expires_at <= now:
        return None
    if token.consumed_at is not None:
        session.revoked_at = now
        audit(db, "refresh_reuse_detected", target=user.id)
        return None
    token.consumed_at = now
    db.flush()
    raw_token = _issue_refresh(db, session)
    audit(db, "refresh_rotated", actor=user.id, target=user.id)
    return user, session, raw_token


def logout(db: Session, raw_token: str) -> None:
    found = _find_session(db, raw_token)
    if found is None:
        return
    user, session, _ = found
    if session.revoked_at is None:
        session.revoked_at = utc_now()
        audit(db, "logout", actor=user.id, target=user.id)


def revoke_user_sessions(db: Session, user: User) -> None:
    db.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=utc_now())
    )
