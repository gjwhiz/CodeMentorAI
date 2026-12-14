from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select

from codementorai.assignments.models import Assignment, AssignmentTestCase, AssignmentVersion, ReferenceSolution
from codementorai.classrooms.models import Classroom
from codementorai.db.session import Database
from codementorai.diagnostics import adapter
from codementorai.diagnostics.models import Diagnosis
from codementorai.submissions.models import Submission, TestExecution

MAX_ATTEMPTS = 2
LEASE_SECONDS = 30
ERROR_CATEGORIES = {"compile_error": "syntax_error", "runtime_error": "runtime_error",
                    "memory_limit": "runtime_error", "timeout": "timeout"}


@dataclass(frozen=True)
class Work:
    submission_id: UUID
    token: UUID
    decision: adapter.Outcome | None
    source: str = ""
    references: tuple[str, ...] = ()
    cases: tuple[dict, ...] = ()


def evidence_query(submission_id: UUID, version_id: UUID):
    return select(AssignmentTestCase, TestExecution).outerjoin(
        TestExecution, (TestExecution.submission_id == submission_id) &
        (TestExecution.version_id == AssignmentTestCase.version_id) &
        (TestExecution.position == AssignmentTestCase.position),
    ).where(AssignmentTestCase.version_id == version_id).order_by(AssignmentTestCase.position)


def classroom_policy(db, assignment_id, *, lock=False):
    query = select(Classroom.ml_assistance_enabled).join(
        Assignment, Assignment.classroom_id == Classroom.id,
    ).where(Assignment.id == assignment_id)
    if lock:
        query = query.with_for_update(read=True, of=Classroom)
    return db.scalar(query)


def snapshot(db, row, submission, enabled: bool) -> Work:
    def resolved(decision):
        return Work(row.submission_id, row.claim_token, decision)

    verdict = submission.verdict
    if verdict == "passed":
        return resolved(adapter.Outcome("correct", "all_tests_passed"))
    if verdict in ERROR_CATEGORIES:
        return resolved(adapter.Outcome(ERROR_CATEGORIES[verdict], "deterministic_error"))
    if verdict != "wrong_answer" or submission.language != "python":
        return resolved(adapter.fallback("unsupported_language"))
    if not enabled or not classroom_policy(db, submission.assignment_id):
        return resolved(adapter.fallback("assistance_disabled"))

    version = db.get(AssignmentVersion, submission.version_id)
    references = tuple(db.scalars(select(ReferenceSolution.source_code).where(
        ReferenceSolution.version_id == version.id,
        ReferenceSolution.language == "python",
        ReferenceSolution.validation_status == "passed",
        ReferenceSolution.validated_generation == version.generation,
    ).order_by(ReferenceSolution.slot)))
    if not references:
        return resolved(adapter.fallback("missing_reference"))
    evidence = db.execute(evidence_query(submission.id, version.id)).all()
    if (not evidence or len(evidence) != submission.passed_tests + submission.failed_tests or
            any(result is None or result.verdict not in {"passed", "wrong_answer"} for _, result in evidence) or
            sum(result.verdict == "passed" for _, result in evidence) != submission.passed_tests):
        return resolved(adapter.fallback("missing_evidence"))
    if any(len(result.stdout) >= 2048 for _, result in evidence):
        return resolved(adapter.fallback("truncated_evidence"))
    tests = tuple({"expected": case.expected_output, "actual": result.stdout.strip(),
                   "executed": True, "passed": result.verdict == "passed"}
                  for case, result in evidence)
    return Work(row.submission_id, row.claim_token, None, submission.source_code, references, tests)


def apply(row, outcome, now):
    row.status, row.category, row.reason = outcome.status, outcome.category, outcome.reason
    row.advisory = outcome.advisory
    row.ml_used = outcome.ml_used
    row.model_version = adapter.MODEL_VERSION if outcome.ml_used else None
    row.prediction_score = outcome.prediction_score
    row.reference_similarity = outcome.reference_similarity
    row.claim_token = row.lease_until = None
    row.completed_at = now


def claim(database: Database, enabled: bool) -> Work | None:
    with database.session.begin() as db:
        now = db.scalar(select(func.clock_timestamp()))
        row = db.scalar(select(Diagnosis).where(or_(
            Diagnosis.status == "queued",
            and_(Diagnosis.status == "running", Diagnosis.lease_until <= now),
        )).order_by(Diagnosis.created_at, Diagnosis.submission_id).limit(1).with_for_update(skip_locked=True))
        if row is None:
            return None
        if row.attempts >= MAX_ATTEMPTS:
            apply(row, adapter.fallback("attempts_exhausted"), now)
            return None
        row.attempts += 1
        row.status = "running"
        row.claim_token = uuid4()
        row.lease_until = now + timedelta(seconds=LEASE_SECONDS)
        submission = db.get(Submission, row.submission_id)
        return snapshot(db, row, submission, enabled)


def finalize(database: Database, work: Work, outcome: adapter.Outcome) -> bool:
    with database.session.begin() as db:
        row = db.get(Diagnosis, work.submission_id, with_for_update=True)
        now = db.scalar(select(func.clock_timestamp()))
        if (row is None or row.status != "running" or row.claim_token != work.token or
                row.lease_until is None or row.lease_until <= now):
            return False
        if work.decision is None:
            submission = db.get(Submission, work.submission_id)
            if not classroom_policy(db, submission.assignment_id, lock=True):
                outcome = adapter.fallback("assistance_disabled")
        apply(row, outcome, now)
        return True


def process_one(database: Database, enabled: bool) -> bool:
    work = claim(database, enabled)
    if work is None:
        return False
    result = work.decision
    if result is None:
        result = adapter.infer(work.source, work.references, work.cases)
    finalize(database, work, result)
    return True
