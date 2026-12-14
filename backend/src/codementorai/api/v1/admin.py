from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import AfterValidator
from sqlalchemy import or_, select

from codementorai.api.errors import ApiError, no_cache
from codementorai.api.validation import MAX_OFFSET, single_line
from codementorai.auth import accounts
from codementorai.auth.access import (
    DB, Principal, authenticated_user, authorize_admin_mutation, check_role, require_roles,
)
from codementorai.auth.security import hash_password, verify_password
from codementorai.auth.models import Role, User
from codementorai.auth.schemas import CreateUser, PatchUser, ResetPassword, UserView


router = APIRouter(prefix="/admin/users", tags=["Account administration"], dependencies=[Depends(no_cache)])
admin_only = [Depends(require_roles(Role.ADMIN))]


@router.post("", status_code=201)
def create_user(payload: CreateUser, db: DB, identity: Principal) -> UserView:
    with db.begin():
        check_role(authenticated_user(db, identity), (Role.ADMIN,))
    encoded = hash_password(payload.temporary_password.get_secret_value())
    with db.begin():
        actor = authorize_admin_mutation(db, identity)
        return UserView.model_validate(accounts.create_user(
            db, payload, actor_id=actor.id, password_hash=encoded,
        ))


@router.get("", dependencies=admin_only)
def list_users(
    db: DB,
    q: Annotated[str, Query(max_length=120), AfterValidator(single_line)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> list[UserView]:
    query = select(User)
    if q:
        query = query.where(or_(User.full_name.icontains(q, autoescape=True), User.email.icontains(q, autoescape=True)))
    users = db.scalars(query.order_by(User.created_at, User.id).offset(offset).limit(limit))
    return [UserView.model_validate(user) for user in users]


@router.get("/{user_id}", dependencies=admin_only)
def get_user(user_id: UUID, db: DB) -> UserView:
    return UserView.model_validate(accounts.get_user(db, user_id))


@router.patch("/{user_id}")
def update_user(user_id: UUID, payload: PatchUser, db: DB, identity: Principal) -> UserView:
    with db.begin():
        actor = authorize_admin_mutation(db, identity)
        user = accounts.get_user(db, user_id, lock=True)
        accounts.patch_user(db, user, payload, actor)
        return UserView.model_validate(user)


@router.post("/{user_id}/reset-password", status_code=204)
def reset_password(user_id: UUID, payload: ResetPassword, db: DB, identity: Principal) -> None:
    with db.begin():
        check_role(authenticated_user(db, identity), (Role.ADMIN,))
        previous_hash = accounts.get_user(db, user_id).password_hash
    password = payload.temporary_password.get_secret_value()
    encoded = None if verify_password(password, previous_hash) else hash_password(password)
    with db.begin():
        actor = authorize_admin_mutation(db, identity)
        user = accounts.get_user(db, user_id, lock=True)
        if user.password_hash != previous_hash:
            raise ApiError(409, "password_changed", "Password changed during the request. Retry the reset.")
        if encoded is None:
            raise ApiError(422, "password_reuse", "Choose a different password.")
        accounts.apply_password_hash(db, user, encoded, actor=actor, temporary=True)
