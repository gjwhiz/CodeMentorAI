from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from codementorai.api.errors import ApiError
from codementorai.auth.models import Role, User
from codementorai.auth.schemas import CreateUser, PatchUser
from codementorai.auth.security import hash_password, verify_password
from codementorai.auth.sessions import audit, revoke_user_sessions
from codementorai.classrooms.account_policy import protect_classroom_relationships


def _flush_account(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_users_email":
            raise ApiError(409, "email_unavailable", "An account already uses this email.") from None
        raise


def create_user(
    db: Session, values: CreateUser, *, actor_id: UUID | None, password_hash: str | None = None,
) -> User:
    user = User(
        full_name=values.full_name,
        email=values.email,
        role=values.role.value,
        password_hash=password_hash if password_hash is not None else hash_password(values.temporary_password.get_secret_value()),
    )
    db.add(user)
    _flush_account(db)
    audit(db, "account_created" if actor_id else "initial_admin_created", actor=actor_id, target=user.id)
    return user


def get_user(db: Session, user_id: UUID, *, lock: bool = False) -> User:
    query = select(User).where(User.id == user_id)
    if lock:
        query = query.with_for_update()
    user = db.scalar(query)
    if user is None:
        raise ApiError(404, "user_not_found", "User not found.")
    return user


def patch_user(db: Session, user: User, changes: PatchUser, actor: User) -> None:
    fields = changes.model_dump(exclude_unset=True, mode="json")
    if (
        user.is_active and user.role == Role.ADMIN
        and (fields.get("is_active") is False or fields.get("role", user.role) != Role.ADMIN)
    ):
        active_admins = db.scalar(
            select(func.count()).select_from(User).where(User.is_active, User.role == Role.ADMIN)
        )
        if active_admins == 1:
            raise ApiError(409, "last_admin", "An active administrator must remain.")
    protect_classroom_relationships(db, user, fields, actor.id)
    sensitive = any(
        name in fields and fields[name] != getattr(user, name) for name in ("email", "is_active", "role")
    )
    for name, value in fields.items():
        setattr(user, name, value)
    _flush_account(db)
    if sensitive:
        revoke_user_sessions(db, user)
    audit(db, "account_security_updated" if sensitive else "account_updated", actor=actor.id, target=user.id)


def set_password(db: Session, user: User, password: str, *, actor: User, temporary: bool) -> None:
    if verify_password(password, user.password_hash):
        raise ApiError(422, "password_reuse", "Choose a different password.")
    apply_password_hash(db, user, hash_password(password), actor=actor, temporary=temporary)


def apply_password_hash(db: Session, user: User, encoded: str, *, actor: User, temporary: bool) -> None:
    user.password_hash = encoded
    user.must_change_password = temporary
    revoke_user_sessions(db, user)
    audit(db, "password_reset" if temporary else "password_changed", actor=actor.id, target=user.id)
