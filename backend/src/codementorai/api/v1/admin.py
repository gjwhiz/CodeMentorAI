from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select

from codementorai.auth import accounts
from codementorai.auth.access import DB, Principal, authorize_admin_mutation, require_roles
from codementorai.auth.models import Role, User
from codementorai.auth.schemas import CreateUser, PatchUser, ResetPassword, UserView


def no_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/admin/users", tags=["Account administration"], dependencies=[Depends(no_cache)])
admin_only = [Depends(require_roles(Role.ADMIN))]


@router.post("", status_code=201)
def create_user(payload: CreateUser, db: DB, identity: Principal) -> UserView:
    with db.begin():
        actor = authorize_admin_mutation(db, identity)
        return UserView.model_validate(accounts.create_user(db, payload, actor_id=actor.id))


@router.get("", dependencies=admin_only)
def list_users(
    db: DB,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[UserView]:
    users = db.scalars(select(User).order_by(User.created_at, User.id).offset(offset).limit(limit))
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
        actor = authorize_admin_mutation(db, identity)
        user = accounts.get_user(db, user_id, lock=True)
        accounts.set_password(db, user, payload.temporary_password.get_secret_value(), actor=actor, temporary=True)
