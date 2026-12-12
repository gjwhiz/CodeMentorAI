from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from codementorai.api.errors import ApiError, error_response
from codementorai.auth import sessions
from codementorai.auth.access import (
    AuthSettings, DB, Principal, authenticated_user, authentication_failed,
    get_current_user, require_browser_origin,
)
from codementorai.auth.accounts import set_password
from codementorai.auth.models import RefreshSession, User, utc_now
from codementorai.auth.schemas import AccessView, ChangePassword, Login, UserView
from codementorai.auth.security import access_token, verify_password
from codementorai.config import Settings

router = APIRouter(prefix="/auth", tags=["Authentication"])
browser_only = [Depends(require_browser_origin)]
COOKIE_PATH = "/api/v1/auth"


def cookie_name(settings: Settings) -> str:
    return "__Secure-codementor_refresh" if settings.auth_cookie_secure else "codementor_refresh"


def clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        cookie_name(settings), path=COOKIE_PATH, secure=settings.auth_cookie_secure,
        httponly=True, samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"


def issue_tokens(
    response: Response, settings: Settings, user: User, session: RefreshSession, refresh: str
) -> AccessView:
    token, expires_in = access_token(settings, session)
    response.set_cookie(
        cookie_name(settings), refresh, path=COOKIE_PATH,
        max_age=max(0, (session.expires_at - utc_now()) // timedelta(seconds=1)),
        secure=settings.auth_cookie_secure, httponly=True, samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return AccessView(
        access_token=token, expires_in=expires_in, must_change_password=user.must_change_password,
    )


@router.post("/login", dependencies=browser_only)
def login(payload: Login, request: Request, response: Response, settings: AuthSettings, db: DB) -> AccessView:
    peer = request.client.host if request.client else "unknown"
    with db.begin():
        allowed = sessions.allow_login(db, settings, peer, payload.email)
    if not allowed:
        raise ApiError(
            429, "login_throttled", "Try again later.",
            {"Retry-After": str(int(sessions.LOGIN_INTERVAL.total_seconds()))},
        )
    with db.begin():
        result = sessions.sign_in(db, payload.email, payload.password.get_secret_value())
        if result is not None:
            return issue_tokens(response, settings, *result)
    raise authentication_failed()


@router.post("/refresh", dependencies=browser_only, response_model=AccessView)
def refresh(request: Request, response: Response, settings: AuthSettings, db: DB):
    with db.begin():
        result = sessions.rotate(db, request.cookies.get(cookie_name(settings), ""))
        if result is not None:
            return issue_tokens(response, settings, *result)
    failure = authentication_failed()
    rejected = error_response(failure.status_code, failure.code, failure.message, failure.headers)
    clear_cookie(rejected, settings)
    return rejected


@router.post("/logout", dependencies=browser_only, status_code=204)
def logout(request: Request, response: Response, settings: AuthSettings, db: DB) -> None:
    with db.begin():
        sessions.logout(db, request.cookies.get(cookie_name(settings), ""))
    clear_cookie(response, settings)


@router.get("/me")
def me(response: Response, user: Annotated[User, Depends(get_current_user)]) -> UserView:
    response.headers["Cache-Control"] = "no-store"
    return UserView.model_validate(user)


@router.post("/change-password", status_code=204)
def change_password(
    payload: ChangePassword, response: Response, settings: AuthSettings, db: DB, identity: Principal,
) -> None:
    with db.begin():
        user = authenticated_user(db, identity, lock=True)
        valid = verify_password(payload.current_password.get_secret_value(), user.password_hash)
        if valid:
            set_password(db, user, payload.new_password.get_secret_value(), actor=user, temporary=False)
        else:
            sessions.audit(db, "password_change_failed", actor=user.id, target=user.id)
    if not valid:
        raise authentication_failed()
    clear_cookie(response, settings)
