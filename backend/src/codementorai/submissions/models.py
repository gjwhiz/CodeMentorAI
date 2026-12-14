from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from codementorai.db.base import Base

CASE_VERDICTS = ("passed", "wrong_answer", "compile_error", "runtime_error", "timeout", "memory_limit")
CASE_ENUM = "(" + ", ".join(repr(value) for value in CASE_VERDICTS) + ")"


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        ForeignKeyConstraint(
            ("version_id", "assignment_id", "language"),
            ("assignment_versions.id", "assignment_versions.assignment_id", "assignment_versions.language"),
        ),
        UniqueConstraint("id", "version_id"),
        UniqueConstraint("student_id", "idempotency_key"),
        Index("ix_submissions_student_created", "student_id", "created_at"),
        Index("ix_submissions_assignment_created", "assignment_id", "created_at"),
        Index("ix_submissions_status", "status"),
        CheckConstraint("length(btrim(source_code)) BETWEEN 1 AND 20000", name="source_size"),
        CheckConstraint(f"verdict IN {CASE_ENUM}", name="verdict"),
        CheckConstraint(
            "(status IN ('queued','running') AND completed_at IS NULL AND failure_code IS NULL) OR "
            "(status = 'completed' AND completed_at IS NOT NULL AND verdict IS NOT NULL AND failure_code IS NULL) OR "
            "(status = 'failed' AND completed_at IS NOT NULL AND failure_code IS NOT NULL AND failure_code IN ('grading_unavailable'))",
            name="lifecycle",
        ),
        CheckConstraint(
            "(status = 'completed' AND score IS NOT NULL AND score BETWEEN 0 AND 100 "
            "AND passed_tests IS NOT NULL AND failed_tests IS NOT NULL AND passed_tests >= 0 AND failed_tests >= 0 "
            "AND passed_tests + failed_tests BETWEEN 1 AND 20) OR "
            "(status <> 'completed' AND score IS NULL AND verdict IS NULL AND passed_tests IS NULL AND failed_tests IS NULL)",
            name="grade",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    student_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    assignment_id: Mapped[UUID] = mapped_column(Uuid)
    version_id: Mapped[UUID] = mapped_column(Uuid)
    language: Mapped[str] = mapped_column(String(6))
    source_code: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10), default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[float | None]
    verdict: Mapped[str | None] = mapped_column(String(16))
    passed_tests: Mapped[int | None]
    failed_tests: Mapped[int | None]
    failure_code: Mapped[str | None] = mapped_column(String(24))


class GradingJob(Base):
    __tablename__ = "grading_jobs"
    __table_args__ = (
        Index("ix_grading_jobs_available", "available_at", "submission_id",
              postgresql_where=text("available_at IS NOT NULL")),
        Index("ix_grading_jobs_lease", "lease_until"),
        CheckConstraint("attempts BETWEEN 0 AND 3", name="bounded_attempts"),
        CheckConstraint("(claim_token IS NULL) = (lease_until IS NULL)", name="paired_lease"),
    )

    submission_id: Mapped[UUID] = mapped_column(ForeignKey("submissions.id"), primary_key=True)
    attempts: Mapped[int] = mapped_column(default=0)
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_token: Mapped[UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TestExecution(Base):
    __tablename__ = "submission_test_results"
    __table_args__ = (
        ForeignKeyConstraint(("submission_id", "version_id"), ("submissions.id", "submissions.version_id")),
        ForeignKeyConstraint(("version_id", "position"), ("assignment_test_cases.version_id", "assignment_test_cases.position")),
        Index("ix_submission_test_results_case", "version_id", "position"),
        CheckConstraint(f"verdict IN {CASE_ENUM}", name="verdict"),
        CheckConstraint("length(stdout) <= 2048 AND length(stderr) <= 2048", name="evidence_size"),
    )

    submission_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[UUID] = mapped_column(Uuid)
    verdict: Mapped[str] = mapped_column(String(16))
    stdout: Mapped[str] = mapped_column(Text)
    stderr: Mapped[str] = mapped_column(Text)
