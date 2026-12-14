from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from codementorai.db.base import Base


class Diagnosis(Base):
    __tablename__ = "submission_diagnoses"
    __table_args__ = (
        Index("ix_submission_diagnoses_pending", "created_at", "submission_id",
              postgresql_where=text("status IN ('queued', 'running')")),
        CheckConstraint("attempts BETWEEN 0 AND 2", name="attempts"),
        CheckConstraint(
            "(status = 'queued' AND claim_token IS NULL AND lease_until IS NULL AND completed_at IS NULL "
            "AND category IS NULL AND reason IS NULL) OR "
            "(status = 'running' AND claim_token IS NOT NULL AND lease_until IS NOT NULL AND completed_at IS NULL "
            "AND category IS NULL AND reason IS NULL) OR "
            "(status IN ('available', 'fallback') AND completed_at IS NOT NULL AND category IS NOT NULL "
            "AND reason IS NOT NULL AND claim_token IS NULL AND lease_until IS NULL)",
            name="lifecycle",
        ),
        CheckConstraint(
            "(NOT ml_used AND model_version IS NULL AND prediction_score IS NULL AND reference_similarity IS NULL) OR "
            "(ml_used AND model_version IS NOT NULL AND prediction_score IS NOT NULL AND prediction_score BETWEEN 0 AND 1 "
            "AND reference_similarity IS NOT NULL AND reference_similarity BETWEEN 0 AND 1)",
            name="model_metadata",
        ),
        CheckConstraint(
            "NOT advisory OR (status = 'available' AND ml_used AND category IN "
            "('arithmetic', 'control_flow', 'initialization', 'variable_update', 'output_return'))",
            name="advisory",
        ),
        CheckConstraint(
            "category IS NULL OR category IN ('correct', 'unknown', 'syntax_error', 'runtime_error', 'timeout', "
            "'arithmetic', 'control_flow', 'initialization', 'variable_update', 'output_return')",
            name="controlled_category",
        ),
    )

    submission_id: Mapped[UUID] = mapped_column(ForeignKey("submissions.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), server_default="queued")
    category: Mapped[str | None] = mapped_column(String(24))
    reason: Mapped[str | None] = mapped_column(String(40))
    ml_used: Mapped[bool] = mapped_column(server_default=text("false"))
    advisory: Mapped[bool] = mapped_column(server_default=text("false"))
    model_version: Mapped[str | None] = mapped_column(String(16))
    prediction_score: Mapped[float | None]
    reference_similarity: Mapped[float | None]
    attempts: Mapped[int] = mapped_column(server_default="0")
    claim_token: Mapped[UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
