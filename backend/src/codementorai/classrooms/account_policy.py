from uuid import UUID

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from codementorai.api.errors import ApiError
from codementorai.auth.models import Role, User
from codementorai.auth.sessions import audit
from codementorai.classrooms.models import Classroom, ClassroomJoinCode, ClassroomMembership


def protect_classroom_relationships(db: Session, user: User, fields: dict, actor_id: UUID) -> None:
    if fields.get("role", user.role) != user.role:
        if user.role == Role.TEACHER and db.scalar(select(exists().where(
            Classroom.teacher_id == user.id, Classroom.archived_at.is_(None),
        ))):
            raise ApiError(409, "teacher_owns_classrooms", "Archive the teacher's classrooms first.")
        if user.role == Role.STUDENT and db.scalar(select(exists().where(
            ClassroomMembership.student_id == user.id, ClassroomMembership.removed_at.is_(None),
        ))):
            raise ApiError(409, "student_has_memberships", "Remove the student's active memberships first.")

    if user.role == Role.TEACHER and user.is_active and fields.get("is_active") is False:
        classrooms = select(Classroom.id).where(Classroom.teacher_id == user.id)
        revoked = db.scalars(update(ClassroomJoinCode).where(
            ClassroomJoinCode.classroom_id.in_(classrooms), ClassroomJoinCode.revoked_at.is_(None),
        ).values(revoked_at=func.greatest(func.clock_timestamp(), ClassroomJoinCode.created_at)).returning(ClassroomJoinCode.classroom_id)).all()
        for classroom_id in revoked:
            audit(db, "classroom_code_owner_deactivated", actor=actor_id, target=user.id, classroom=classroom_id)
