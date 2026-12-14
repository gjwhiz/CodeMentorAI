from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index,
    String, Text, UniqueConstraint, Uuid, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from codementorai.auth.models import utc_now
from codementorai.db.base import Base


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    classroom_id: Mapped[UUID] = mapped_column(ForeignKey("classrooms.id"), index=True)
    created_by_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssignmentVersion(Base):
    __tablename__ = "assignment_versions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "number"),
        UniqueConstraint("id", "language"),
        UniqueConstraint("id", "assignment_id", "language"),
        Index("uq_assignment_versions_draft", "assignment_id", unique=True,
              postgresql_where=text("published_at IS NULL")),
        CheckConstraint("number > 0 AND generation > 0", name="version_positive"),
        CheckConstraint("difficulty IN ('beginner', 'intermediate', 'advanced')", name="difficulty"),
        CheckConstraint("language IN ('python', 'c')", name="language"),
        CheckConstraint("length(btrim(title)) > 0 AND length(btrim(description)) BETWEEN 1 AND 12000",
                        name="required_text"),
        CheckConstraint("starter_code IS NULL OR length(starter_code) <= 20000", name="starter_size"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    assignment_id: Mapped[UUID] = mapped_column(ForeignKey("assignments.id"))
    number: Mapped[int]
    generation: Mapped[int] = mapped_column(BigInteger, default=1)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    learning_objectives: Mapped[str] = mapped_column(String(4000))
    difficulty: Mapped[str] = mapped_column(String(12))
    language: Mapped[str] = mapped_column(String(6))
    input_format: Mapped[str] = mapped_column(String(4000))
    output_format: Mapped[str] = mapped_column(String(4000))
    constraints: Mapped[str] = mapped_column(String(4000))
    starter_code: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssignmentTestCase(Base):
    __tablename__ = "assignment_test_cases"
    __table_args__ = (
        UniqueConstraint("version_id", "position"),
        CheckConstraint("position BETWEEN 1 AND 20", name="position"),
        CheckConstraint("visibility IN ('public', 'hidden')", name="visibility"),
        CheckConstraint("length(input) <= 8000 AND length(expected_output) <= 8000", name="size"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    version_id: Mapped[UUID] = mapped_column(ForeignKey("assignment_versions.id"))
    position: Mapped[int]
    visibility: Mapped[str] = mapped_column(String(6))
    input: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)


class ReferenceSolution(Base):
    __tablename__ = "reference_solutions"
    __table_args__ = (
        ForeignKeyConstraint(("version_id", "language"), ("assignment_versions.id", "assignment_versions.language")),
        UniqueConstraint("version_id", "slot"),
        CheckConstraint("slot BETWEEN 1 AND 3", name="slot"),
        CheckConstraint("length(btrim(source_code)) BETWEEN 1 AND 20000", name="source_size"),
        CheckConstraint(
            "(validation_status = 'pending' AND validated_at IS NULL AND validated_generation IS NULL) OR "
            "(validation_status IN ('passed', 'failed') AND validated_at IS NOT NULL "
            "AND validated_generation IS NOT NULL AND validated_generation > 0)",
            name="validation_state",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    version_id: Mapped[UUID] = mapped_column(Uuid)
    language: Mapped[str] = mapped_column(String(6))
    slot: Mapped[int]
    source_code: Mapped[str] = mapped_column(Text)
    validation_status: Mapped[str] = mapped_column(String(7), default="pending")
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    validated_generation: Mapped[int | None] = mapped_column(BigInteger)


class ConceptTag(Base):
    __tablename__ = "concept_tags"
    __table_args__ = (
        CheckConstraint("name ~ '^[a-z0-9][a-z0-9-]{0,39}$'", name="slug"),
    )

    name: Mapped[str] = mapped_column(String(40), primary_key=True)


class AssignmentConcept(Base):
    __tablename__ = "assignment_concepts"
    __table_args__ = (
        UniqueConstraint("version_id", "position"),
        CheckConstraint("position BETWEEN 1 AND 12", name="position"),
    )

    version_id: Mapped[UUID] = mapped_column(ForeignKey("assignment_versions.id"), primary_key=True)
    tag: Mapped[str] = mapped_column(ForeignKey("concept_tags.name"), primary_key=True, index=True)
    position: Mapped[int]
