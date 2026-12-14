from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from codementorai.assignments.schemas import Code, Language

Verdict = Literal["passed", "wrong_answer", "compile_error", "runtime_error", "timeout", "memory_limit"]


class SubmissionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classroom_id: UUID
    assignment_id: UUID
    language: Language
    expected_version_id: UUID | None = None
    source_code: Code

    @model_validator(mode="after")
    def nonempty(self):
        if not self.source_code.strip():
            raise ValueError("Source must contain code.")
        return self


class SubmissionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    assignment_id: UUID
    version_id: UUID
    language: Language
    status: Literal["queued", "running", "completed", "failed"]
    created_at: datetime
    completed_at: datetime | None
    verdict: Verdict | None
    score: float | None
    passed_tests: int | None
    failed_tests: int | None
    failure_code: Literal["grading_unavailable"] | None


class StaffSubmissionView(SubmissionView):
    student_id: UUID


class PublicCaseView(BaseModel):
    position: int
    input: str
    expected_output: str
    verdict: Verdict


class StaffCaseView(PublicCaseView):
    visibility: Literal["public", "hidden"]


class SubmissionResults(SubmissionView):
    cases: list[PublicCaseView]


class StaffSubmissionResults(StaffSubmissionView):
    cases: list[StaffCaseView]


class SubmittedSource(BaseModel):
    language: Language
    source_code: str
