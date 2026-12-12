from datetime import timedelta
from secrets import choice
from uuid import UUID

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from codementorai.api.errors import ApiError
from codementorai.auth.models import Role, User, utc_now
from codementorai.auth.security import token_hash
from codementorai.auth.sessions import audit
from codementorai.classrooms.models import Classroom, ClassroomJoinCode, ClassroomMembership
from codementorai.classrooms.schemas import (
    ClassroomFilters, CreateClassroom, JoinCodeView, MemberFilters, MembershipView,
)

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 20


def classroom_scope(actor: User):
    query = select(Classroom)
    if actor.role == Role.ADMIN:
        return query
    if actor.role == Role.TEACHER:
        return query.where(Classroom.teacher_id == actor.id)
    return query.where(exists().where(
        ClassroomMembership.classroom_id == Classroom.id,
        ClassroomMembership.student_id == actor.id,
        ClassroomMembership.removed_at.is_(None),
    ))


def get_classroom(db: Session, actor: User, classroom_id: UUID, *, lock: bool = False) -> Classroom:
    query = classroom_scope(actor).where(Classroom.id == classroom_id)
    if lock:
        query = query.with_for_update()
    classroom = db.scalar(query)
    if classroom is None:
        raise ApiError(404, "classroom_not_found", "Classroom not found.")
    return classroom


def list_classrooms(db: Session, actor: User, filters: ClassroomFilters):
    query = classroom_scope(actor)
    if filters.archived is not None:
        archive_filter = Classroom.archived_at.is_not(None) if filters.archived else Classroom.archived_at.is_(None)
        query = query.where(archive_filter)
    if filters.q:
        query = query.where(or_(
            Classroom.name.icontains(filters.q, autoescape=True),
            Classroom.subject.icontains(filters.q, autoescape=True),
        ))
    return db.scalars(query.order_by(Classroom.created_at.desc(), Classroom.id)
                      .offset(filters.offset).limit(filters.limit))


def _active_teacher(db: Session, teacher_id: UUID) -> bool:
    return db.scalar(select(exists().where(
        User.id == teacher_id, User.role == Role.TEACHER, User.is_active,
    )))


def create_classroom(db: Session, actor: User, payload: CreateClassroom) -> Classroom:
    teacher_id = payload.teacher_id
    if actor.role == Role.TEACHER:
        if teacher_id is not None and teacher_id != actor.id:
            raise ApiError(403, "forbidden", "Teachers can create classrooms only for themselves.")
        teacher_id = actor.id
    if teacher_id is None or not _active_teacher(db, teacher_id):
        raise ApiError(422, "teacher_unavailable", "Select an active teacher.")
    classroom = Classroom(teacher_id=teacher_id, **payload.model_dump(exclude={"teacher_id"}))
    db.add(classroom)
    db.flush()
    audit(db, "classroom_created", actor=actor.id, target=teacher_id, classroom=classroom.id)
    return classroom


def require_open(classroom: Classroom) -> None:
    if classroom.archived_at is not None:
        raise ApiError(409, "classroom_archived", "Classroom is archived.")


def require_active_owner(db: Session, classroom: Classroom) -> None:
    if not _active_teacher(db, classroom.teacher_id):
        raise ApiError(409, "classroom_owner_inactive", "The classroom owner is inactive.")


def archive_classroom(db: Session, classroom: Classroom, actor: User) -> None:
    if classroom.archived_at is not None:
        return
    classroom.archived_at = utc_now()
    revoke_codes(db, classroom.id)
    audit(db, "classroom_archived", actor=actor.id, classroom=classroom.id)


def member_view(member: ClassroomMembership, student: User) -> MembershipView:
    return MembershipView(
        id=member.id, classroom_id=member.classroom_id, student_id=student.id,
        student_name=student.full_name, student_email=student.email, student_is_active=student.is_active,
        enrolled_by_id=member.enrolled_by_id, enrolled_at=member.enrolled_at,
        removed_by_id=member.removed_by_id, removed_at=member.removed_at,
    )


def list_members(db: Session, classroom_id: UUID, filters: MemberFilters) -> list[MembershipView]:
    query = select(ClassroomMembership, User).join(User, User.id == ClassroomMembership.student_id)
    query = query.where(ClassroomMembership.classroom_id == classroom_id)
    if not filters.include_removed:
        query = query.where(ClassroomMembership.removed_at.is_(None))
    if filters.q:
        query = query.where(or_(
            User.full_name.icontains(filters.q, autoescape=True),
            User.email.icontains(filters.q, autoescape=True),
        ))
    rows = db.execute(query.order_by(ClassroomMembership.enrolled_at.desc(), ClassroomMembership.id)
                      .offset(filters.offset).limit(filters.limit))
    return [member_view(member, student) for member, student in rows]


def _insert_membership(
    db: Session, classroom_id: UUID, student_id: UUID, actor_id: UUID
) -> ClassroomMembership | None:
    statement = insert(ClassroomMembership).values(
        classroom_id=classroom_id, student_id=student_id, enrolled_by_id=actor_id,
    )
    return db.scalar(statement.on_conflict_do_nothing(
        index_elements=[ClassroomMembership.classroom_id, ClassroomMembership.student_id],
        index_where=ClassroomMembership.removed_at.is_(None),
    ).returning(ClassroomMembership))


def enrol_student(db: Session, classroom: Classroom, student_id: UUID, actor: User) -> MembershipView:
    require_open(classroom)
    require_active_owner(db, classroom)
    student = db.get(User, student_id)
    if student is None or student.role != Role.STUDENT or not student.is_active:
        raise ApiError(422, "student_unavailable", "Select an active student.")
    member = _insert_membership(db, classroom.id, student.id, actor.id)
    if member is None:
        raise ApiError(409, "already_enrolled", "Student already has an active membership.")
    audit(db, "classroom_member_added", actor=actor.id, target=student.id, classroom=classroom.id)
    return member_view(member, student)


def _advance_join_order(db: Session, classroom: Classroom) -> int:
    # Call under the classroom row lock. This internal update preserves the public metadata timestamp.
    return db.execute(update(Classroom).where(Classroom.id == classroom.id).values(
        join_order=Classroom.join_order + 1, updated_at=Classroom.updated_at,
    ).returning(Classroom.join_order)).scalar_one()


def remove_student(db: Session, classroom: Classroom, student_id: UUID, actor: User) -> None:
    order = _advance_join_order(db, classroom)
    removed = db.scalar(update(ClassroomMembership).where(
        ClassroomMembership.classroom_id == classroom.id,
        ClassroomMembership.student_id == student_id,
        ClassroomMembership.removed_at.is_(None),
    ).values(
        removed_at=func.greatest(func.clock_timestamp(), ClassroomMembership.enrolled_at),
        removed_order=order,
        removed_by_id=actor.id,
    ).returning(ClassroomMembership.id))
    if removed is None:
        raise ApiError(404, "membership_not_found", "Active membership not found.")
    audit(db, "classroom_member_removed", actor=actor.id, target=student_id, classroom=classroom.id)


def revoke_codes(db: Session, classroom_id: UUID) -> bool:
    updated = db.scalar(update(ClassroomJoinCode).where(
        ClassroomJoinCode.classroom_id == classroom_id,
        ClassroomJoinCode.revoked_at.is_(None),
    ).values(revoked_at=func.greatest(func.clock_timestamp(), ClassroomJoinCode.created_at)).returning(ClassroomJoinCode.classroom_id))
    return updated is not None


def generate_code(db: Session, classroom: Classroom, actor: User, hours: int) -> JoinCodeView:
    require_open(classroom)
    require_active_owner(db, classroom)
    revoke_codes(db, classroom.id)
    code = "".join(choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    order = _advance_join_order(db, classroom)
    now = db.scalar(select(func.clock_timestamp()))
    expires_at = now + timedelta(hours=hours)
    db.add(ClassroomJoinCode(
        code_hash=token_hash(code), classroom_id=classroom.id, created_by_id=actor.id,
        issued_order=order, created_at=now, expires_at=expires_at,
    ))
    audit(db, "classroom_code_generated", actor=actor.id, classroom=classroom.id)
    return JoinCodeView(code=code, expires_at=expires_at)


def join_by_code(db: Session, actor: User, raw_code: str) -> Classroom:
    code = raw_code.strip().upper()
    unavailable = ApiError(404, "join_code_unavailable", "Join code is unavailable.")
    if len(code) != CODE_LENGTH or any(character not in CODE_ALPHABET for character in code):
        raise unavailable
    hashed = token_hash(code)
    classroom_id = db.scalar(select(ClassroomJoinCode.classroom_id).where(
        ClassroomJoinCode.code_hash == hashed,
    ))
    if classroom_id is None:
        raise unavailable
    classroom = db.scalar(select(Classroom).where(Classroom.id == classroom_id).with_for_update())
    if classroom is None or classroom.archived_at is not None or not _active_teacher(db, classroom.teacher_id):
        raise unavailable
    # Recheck after taking the same classroom lock used by revocation and rotation.
    removed_since_issue = select(ClassroomMembership.id).where(
        ClassroomMembership.classroom_id == classroom.id,
        ClassroomMembership.student_id == actor.id,
        ClassroomMembership.removed_order >= ClassroomJoinCode.issued_order,
    ).exists()
    usable = db.scalar(select(ClassroomJoinCode.code_hash).where(
        ClassroomJoinCode.code_hash == hashed, ClassroomJoinCode.revoked_at.is_(None),
        ClassroomJoinCode.expires_at > func.clock_timestamp(), ~removed_since_issue,
    ))
    if usable is None:
        raise unavailable
    if _insert_membership(db, classroom.id, actor.id, actor.id) is not None:
        audit(db, "classroom_joined", actor=actor.id, target=actor.id, classroom=classroom.id)
    return classroom
