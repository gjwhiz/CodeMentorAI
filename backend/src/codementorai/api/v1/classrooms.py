from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from codementorai.api.errors import ApiError, no_cache
from codementorai.auth.access import (
    AuthSettings, DB, Principal, authenticated_user, check_role, lock_account_administration,
    require_roles,
)
from codementorai.auth.models import Role, User, utc_now
from codementorai.auth.security import Identity, limit_key
from codementorai.auth.sessions import LOGIN_INTERVAL, audit, take_attempt
from codementorai.classrooms import service
from codementorai.classrooms.schemas import (
    ClassroomFilters, ClassroomView, CreateClassroom, EnrolStudent, GenerateJoinCode,
    JoinClassroom, JoinCodeView, MemberFilters, MembershipView, UpdateClassroom,
)

router = APIRouter(prefix="/classrooms", tags=["Classrooms"], dependencies=[Depends(no_cache)])
MANAGERS = (Role.ADMIN, Role.TEACHER)
Reader = Annotated[User, Depends(require_roles(*MANAGERS, Role.STUDENT))]
Manager = Annotated[User, Depends(require_roles(*MANAGERS))]
JOIN_PEER_LIMIT = 40
JOIN_USER_LIMIT = 10


def authorize_write(db: Session, identity: Identity, roles: tuple[Role, ...]) -> User:
    # Coordinate with account changes without serializing unrelated classrooms.
    lock_account_administration(db, shared=True)
    actor = authenticated_user(db, identity)
    check_role(actor, roles)
    return actor


@router.post("", status_code=201)
def create(payload: CreateClassroom, db: DB, identity: Principal) -> ClassroomView:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        return ClassroomView.model_validate(service.create_classroom(db, actor, payload))


@router.get("")
def list_classrooms(db: DB, actor: Reader, filters: Annotated[ClassroomFilters, Query()]) -> list[ClassroomView]:
    return [ClassroomView.model_validate(row) for row in service.list_classrooms(db, actor, filters)]


@router.post("/join")
def join(
    payload: JoinClassroom, request: Request, settings: AuthSettings, db: DB, identity: Principal,
) -> ClassroomView:
    peer = request.client.host if request.client else "unknown"
    with db.begin():
        actor = authorize_write(db, identity, (Role.STUDENT,))
        now = utc_now()
        allowed = take_attempt(db, limit_key(settings, "classroom-peer", peer), JOIN_PEER_LIMIT, now)
        if allowed:
            allowed = take_attempt(db, limit_key(settings, "classroom-user", str(actor.id)), JOIN_USER_LIMIT, now)
    if not allowed:
        raise ApiError(429, "classroom_join_throttled", "Try again later.",
                       {"Retry-After": str(int(LOGIN_INTERVAL.total_seconds()))})
    with db.begin():
        actor = authorize_write(db, identity, (Role.STUDENT,))
        return ClassroomView.model_validate(service.join_by_code(db, actor, payload.code.get_secret_value()))


@router.get("/{classroom_id}")
def get(classroom_id: UUID, db: DB, actor: Reader) -> ClassroomView:
    return ClassroomView.model_validate(service.get_classroom(db, actor, classroom_id))


@router.patch("/{classroom_id}")
def update(classroom_id: UUID, payload: UpdateClassroom, db: DB, identity: Principal) -> ClassroomView:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        classroom = service.get_classroom(db, actor, classroom_id, lock=True)
        service.require_open(classroom)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(classroom, field, value)
        db.flush()
        audit(db, "classroom_updated", actor=actor.id, classroom=classroom.id)
        return ClassroomView.model_validate(classroom)


@router.post("/{classroom_id}/archive")
def archive(classroom_id: UUID, db: DB, identity: Principal) -> ClassroomView:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        classroom = service.get_classroom(db, actor, classroom_id, lock=True)
        service.archive_classroom(db, classroom, actor)
        db.flush()
        return ClassroomView.model_validate(classroom)


@router.get("/{classroom_id}/members")
def list_members(
    classroom_id: UUID, db: DB, actor: Manager, filters: Annotated[MemberFilters, Query()],
) -> list[MembershipView]:
    classroom = service.get_classroom(db, actor, classroom_id)
    return service.list_members(db, classroom.id, filters)


@router.post("/{classroom_id}/members", status_code=201)
def enrol(classroom_id: UUID, payload: EnrolStudent, db: DB, identity: Principal) -> MembershipView:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        classroom = service.get_classroom(db, actor, classroom_id, lock=True)
        return service.enrol_student(db, classroom, payload.student_id, actor)


@router.delete("/{classroom_id}/members/{student_id}", status_code=204)
def remove(classroom_id: UUID, student_id: UUID, db: DB, identity: Principal) -> None:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        classroom = service.get_classroom(db, actor, classroom_id, lock=True)
        service.remove_student(db, classroom, student_id, actor)


@router.post("/{classroom_id}/join-code", status_code=201)
def generate(
    classroom_id: UUID, db: DB, identity: Principal, payload: GenerateJoinCode | None = None,
) -> JoinCodeView:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        classroom = service.get_classroom(db, actor, classroom_id, lock=True)
        return service.generate_code(db, classroom, actor, (payload or GenerateJoinCode()).expires_in_hours)


@router.delete("/{classroom_id}/join-code", status_code=204)
def revoke(classroom_id: UUID, db: DB, identity: Principal) -> None:
    with db.begin():
        actor = authorize_write(db, identity, MANAGERS)
        classroom = service.get_classroom(db, actor, classroom_id, lock=True)
        if service.revoke_codes(db, classroom.id):
            audit(db, "classroom_code_revoked", actor=actor.id, classroom=classroom.id)
