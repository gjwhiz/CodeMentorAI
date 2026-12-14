from functools import lru_cache
from runpy import run_path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy import select

from codementorai.api.errors import no_cache
from codementorai.api.v1.submissions import Reader, scoped
from codementorai.assignments.models import AssignmentTestCase
from codementorai.auth.access import (
    AuthSettings, DB, Principal, authenticated_user, check_role, lock_account_administration,
)
from codementorai.auth.models import Role
from codementorai.classrooms.service import get_classroom, require_open
from codementorai.diagnostics.bridge import ROOT
from codementorai.diagnostics.models import Diagnosis
from codementorai.submissions.models import TestExecution

router = APIRouter(tags=["Diagnostics"], dependencies=[Depends(no_cache)])
BASE = "/submissions/{submission_id}"
POLICY = "/classrooms/{classroom_id}/ml-assistance"


class DiagnosticView(BaseModel):
    status: Literal["processing", "available", "fallback", "unavailable"]
    category: str | None = None
    advisory: bool = False


class PublicEvidence(BaseModel):
    input: str
    expected_output: str


class HintView(DiagnosticView):
    level: int
    message: str | None = None
    evidence: PublicEvidence | None = None
    next_hint_available: bool = False


class PolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


class PolicyView(BaseModel):
    enabled: bool
    operator_enabled: bool
    effective: bool


def summary(db, submission):
    if submission.status == "failed":
        return DiagnosticView(status="unavailable")
    if submission.status != "completed":
        return DiagnosticView(status="processing")
    row = db.get(Diagnosis, submission.id)
    if row is None or row.status in {"queued", "running"}:
        return DiagnosticView(status="processing")
    return DiagnosticView(status=row.status, category=row.category, advisory=row.advisory)


@lru_cache(maxsize=1)
def hint_engine():
    # This validated module is pure standard library and loads the trusted hint templates.
    return run_path(str(ROOT / "ml/scripts/hint_engine.py"))["generate_hint"]


def public_hint(db, submission, status: DiagnosticView, level: int) -> HintView:
    fields = status.model_dump()
    if status.category is None:
        return HintView(**fields, level=level)

    execution_error = status.category in {"syntax_error", "runtime_error", "timeout"}
    verdict_filter = (TestExecution.verdict == submission.verdict if execution_error
                      else TestExecution.verdict != "passed")
    # Read only the public fixture selected for evidence, with no learner output fields.
    failure = db.execute(select(
        AssignmentTestCase.input, AssignmentTestCase.expected_output,
    ).join(TestExecution, (TestExecution.version_id == AssignmentTestCase.version_id) &
           (TestExecution.position == AssignmentTestCase.position)).where(
        TestExecution.submission_id == submission.id,
        AssignmentTestCase.visibility == "public",
        verdict_filter,
    ).order_by(AssignmentTestCase.position).limit(1)).first() if level == 3 else None

    # The hint engine needs an execution category and pass/fail shape, not hidden evidence.
    failed = [{"passed": False, "executed": not execution_error, "visibility": "hidden"}
              for _ in range(submission.failed_tests)]
    if failed and failure:
        failed[0].update(visibility="public", input=failure.input, expected=failure.expected_output)
    passed = [{"passed": True, "executed": True} for _ in range(submission.passed_tests)]
    hint = hint_engine()(status.category, failed + passed, level)
    evidence = hint["evidence"]
    return HintView(
        **fields, level=level, message=hint["hint"], next_hint_available=hint["next_hint_available"],
        evidence=PublicEvidence(input=evidence["input"], expected_output=evidence["expected"]) if evidence else None,
    )


@router.get(BASE + "/diagnostic")
def diagnostic(submission_id: UUID, db: DB, actor: Reader) -> DiagnosticView:
    return summary(db, scoped(db, actor, submission_id))


@router.get(BASE + "/feedback")
def feedback(submission_id: UUID, db: DB, actor: Reader) -> HintView:
    submission = scoped(db, actor, submission_id)
    return public_hint(db, submission, summary(db, submission), 1)


@router.get(BASE + "/hints/{level}")
def hint(submission_id: UUID, level: Literal["1", "2", "3"], db: DB, actor: Reader) -> HintView:
    submission = scoped(db, actor, submission_id)
    return public_hint(db, submission, summary(db, submission), int(level))


def policy_view(classroom, settings):
    return PolicyView(enabled=classroom.ml_assistance_enabled, operator_enabled=settings.ml_assistance_enabled,
                      effective=classroom.ml_assistance_enabled and settings.ml_assistance_enabled)


@router.get(POLICY)
def get_policy(classroom_id: UUID, db: DB, actor: Reader, settings: AuthSettings) -> PolicyView:
    check_role(actor, (Role.TEACHER, Role.ADMIN))
    return policy_view(get_classroom(db, actor, classroom_id), settings)


@router.put(POLICY)
def update_policy(classroom_id: UUID, payload: PolicyUpdate, db: DB,
                  identity: Principal, settings: AuthSettings) -> PolicyView:
    with db.begin():
        lock_account_administration(db, shared=True)
        actor = authenticated_user(db, identity)
        check_role(actor, (Role.TEACHER,))
        classroom = get_classroom(db, actor, classroom_id, lock=True)
        require_open(classroom)
        classroom.ml_assistance_enabled = payload.enabled
        return policy_view(classroom, settings)
