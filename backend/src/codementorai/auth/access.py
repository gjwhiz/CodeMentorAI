from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from codementorai.api.errors import ApiError
from codementorai.auth.models import RefreshSession, Role, User
from codementorai.auth.security import Identity, decode_access
from codementorai.config import Settings

bearer = HTTPBearer(auto_error=False)


def get_db(request: Request) -> Generator[Session, None, None]:
    with request.app.state.database.session() as session:
        yield session


def auth_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    if settings.auth_jwt_secret is None:
        raise ApiError(503, "auth_unavailable", "Authentication is unavailable.")
    return settings


DB = Annotated[Session, Depends(get_db)]
AuthSettings = Annotated[Settings, Depends(auth_settings)]


def authentication_failed() -> ApiError:
    return ApiError(
        401, "authentication_failed", "Authentication failed.", {"WWW-Authenticate": "Bearer"}
    )


def get_identity(
    settings: AuthSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Identity:
    if credentials is None or len(credentials.credentials) > 4096:
        raise authentication_failed()
    identity = decode_access(settings, credentials.credentials)
    if identity is None:
        raise authentication_failed()
    return identity


Principal = Annotated[Identity, Depends(get_identity)]


def require_browser_origin(request: Request, settings: AuthSettings) -> None:
    if (
        request.headers.getlist("origin") != [settings.auth_origin]
        or request.headers.getlist("x-csrf-protection") != ["1"]
    ):
        raise ApiError(403, "csrf_failed", "Request origin verification failed.")


def authenticated_user(db: Session, identity: Identity, *, lock: bool = False) -> User:
    query = select(User).where(User.id == identity.user_id)
    if lock:
        query = query.with_for_update()
    user = db.scalar(query)
    if user is None or not user.is_active:
        raise authentication_failed()
    session_id = db.scalar(
        select(RefreshSession.id).where(
            RefreshSession.id == identity.session_id,
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > func.now(),
        )
    )
    if session_id is None:
        raise authentication_failed()
    return user


def get_current_user(db: DB, identity: Principal) -> User:
    return authenticated_user(db, identity)


def check_role(user: User, roles: tuple[Role, ...]) -> None:
    if user.must_change_password:
        raise ApiError(403, "password_change_required", "Change your temporary password first.")
    if user.role not in roles:
        raise ApiError(403, "forbidden", "Permission denied.")


def require_roles(*roles: Role):
    def authorize(user: Annotated[User, Depends(get_current_user)]) -> User:
        check_role(user, roles)
        return user

    return authorize


def lock_account_administration(db: Session, *, shared: bool = False) -> None:
    # Account changes are exclusive. Unrelated classroom writes share the lock.
    function = "pg_advisory_xact_lock_shared" if shared else "pg_advisory_xact_lock"
    db.execute(text(f"SELECT {function}(7081748012)"))


def authorize_admin_mutation(db: Session, identity: Identity) -> User:
    lock_account_administration(db)
    user = authenticated_user(db, identity, lock=True)
    check_role(user, (Role.ADMIN,))
    return user
