from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from codementorai.auth.models import utc_now
from codementorai.db.base import Base


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="name"),
        CheckConstraint("length(btrim(subject)) > 0", name="subject"),
        CheckConstraint("length(btrim(semester)) > 0", name="semester"),
        CheckConstraint("join_order >= 0", name="join_order"),
        CheckConstraint("academic_year BETWEEN 1900 AND 2200", name="academic_year"),
        CheckConstraint("description IS NULL OR length(description) <= 2000", name="description"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    teacher_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    subject: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    semester: Mapped[str] = mapped_column(String(40))
    academic_year: Mapped[int]
    join_order: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ml_assistance_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class ClassroomMembership(Base):
    __tablename__ = "classroom_memberships"
    __table_args__ = (
        CheckConstraint(
            "(removed_at IS NULL AND removed_by_id IS NULL) OR "
            "(removed_at IS NOT NULL AND removed_by_id IS NOT NULL AND removed_at >= enrolled_at)",
            name="removal_history",
        ),
        CheckConstraint(
            "(removed_at IS NULL AND removed_order IS NULL) OR "
            "(removed_at IS NOT NULL AND removed_order IS NOT NULL AND removed_order >= 0)",
            name="removed_order",
        ),
        Index(
            "uq_classroom_memberships_active", "classroom_id", "student_id", unique=True,
            postgresql_where=text("removed_at IS NULL"),
        ),
        Index(
            "ix_classroom_memberships_active_student", "student_id", "classroom_id",
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    classroom_id: Mapped[UUID] = mapped_column(ForeignKey("classrooms.id"), index=True)
    student_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    enrolled_by_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    removed_order: Mapped[int | None] = mapped_column(BigInteger)
    removed_by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClassroomJoinCode(Base):
    __tablename__ = "classroom_join_codes"
    __table_args__ = (
        CheckConstraint("issued_order >= 0", name="issued_order"),
        CheckConstraint("code_hash ~ '^[0-9a-f]{64}$'", name="code_hash"),
        CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '168 hours'",
            name="valid_expiry",
        ),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at", name="revocation_time"),
        Index(
            "uq_classroom_join_codes_unrevoked", "classroom_id", unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    issued_order: Mapped[int] = mapped_column(BigInteger)
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    classroom_id: Mapped[UUID] = mapped_column(ForeignKey("classrooms.id"), index=True)
    created_by_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
