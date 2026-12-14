from datetime import timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, load_only

from codementorai.api.errors import ApiError
from codementorai.assignments.models import Assignment, AssignmentTestCase
from codementorai.assignments.service import get_version, load_assignment
from codementorai.auth.models import Role, User
from codementorai.classrooms.models import Classroom
from codementorai.classrooms.service import get_classroom, classroom_scope
from codementorai.submissions import schemas
from codementorai.submissions.models import GradingJob, Submission, TestExecution

STUDENT_OUTSTANDING = 3
QUEUE_CAPACITY = 100
RATE_LIMIT = 10
ACTIVE = ("queued", "running")


def missing():
    return ApiError(404, "submission_resource_not_found", "Submission resource not found.")


def accept(db: Session, student: User, payload: schemas.SubmissionInput, key: str) -> Submission:
    # Lock admission globally for the bounded queue and all per-student allowances.
    # Take it before any classroom lock; no worker ever takes admission/classroom locks.
    db.execute(text("SELECT pg_advisory_xact_lock(7081748025)"))
    classroom = get_classroom(db, student, payload.classroom_id, lock=True)
    assignment = load_assignment(db, student, classroom.id, payload.assignment_id)
    existing = db.scalar(select(Submission).where(
        Submission.student_id == student.id, Submission.idempotency_key == key,
    ))
    if existing is not None:
        if (existing.assignment_id, existing.language, existing.source_code) != (
            assignment.id, payload.language, payload.source_code,
        ) or (payload.expected_version_id is not None and payload.expected_version_id != existing.version_id):
            raise ApiError(409, "idempotency_conflict", "This key was used with a different request.")
        return existing

    if classroom.archived_at or assignment.archived_at:
        raise ApiError(409, "submission_archived", "This assignment is closed to submissions.")
    version = get_version(db, assignment, student)
    if payload.expected_version_id is not None and payload.expected_version_id != version.id:
        raise ApiError(409, "submission_version_changed", "Open the current published assignment version.")
    now = db.scalar(select(func.clock_timestamp()))
    if version.deadline is not None and now >= version.deadline:
        raise ApiError(409, "submission_deadline", "The assignment deadline has passed.")
    if payload.language != version.language:
        raise ApiError(422, "submission_language", "Use the language selected by the published version.")

    count = select(func.count()).select_from(Submission)
    mine = count.where(Submission.student_id == student.id)
    active = Submission.status.in_(ACTIVE)
    if (db.scalar(mine.where(Submission.created_at > now - timedelta(minutes=1))) >= RATE_LIMIT
        or db.scalar(mine.where(active)) >= STUDENT_OUTSTANDING):
        raise ApiError(429, "submission_limit", "Submission limit reached.", {"Retry-After": "60"})
    if db.scalar(count.where(active)) >= QUEUE_CAPACITY:
        raise ApiError(429, "grading_queue_full", "The grading queue is full.", {"Retry-After": "10"})

    submission = Submission(
        student_id=student.id, assignment_id=assignment.id, version_id=version.id,
        language=version.language, source_code=payload.source_code, idempotency_key=key, created_at=now,
    )
    db.add(submission)
    db.flush()
    db.add(GradingJob(submission_id=submission.id, available_at=now))
    return submission


def selection(actor: User):
    classroom_ids = classroom_scope(actor).with_only_columns(Classroom.id)
    query = (
        select(Submission)
        .join(Assignment, Submission.assignment_id == Assignment.id)
        .where(Assignment.classroom_id.in_(classroom_ids))
        .options(load_only(
            Submission.id, Submission.student_id, Submission.assignment_id, Submission.version_id,
            Submission.language, Submission.status, Submission.created_at, Submission.completed_at,
            Submission.verdict, Submission.score, Submission.passed_tests, Submission.failed_tests,
            Submission.failure_code,
        ))
    )
    if actor.role == Role.STUDENT:
        query = query.where(Submission.student_id == actor.id)
    return query


def view(actor: User, submission: Submission):
    schema = schemas.SubmissionView if actor.role == Role.STUDENT else schemas.StaffSubmissionView
    return schema.model_validate(submission)


def results(db: Session, actor: User, submission: Submission):
    student = actor.role == Role.STUDENT
    output = schemas.SubmissionResults if student else schemas.StaffSubmissionResults
    values = view(actor, submission).model_dump()
    if submission.status != "completed":
        # The worker can finish between the status read and the case read.
        return output(**values, cases=[])
    query = select(
        TestExecution.position, TestExecution.verdict, AssignmentTestCase.input,
        AssignmentTestCase.expected_output, AssignmentTestCase.visibility,
    ).join(AssignmentTestCase, (AssignmentTestCase.version_id == TestExecution.version_id) &
           (AssignmentTestCase.position == TestExecution.position)).where(TestExecution.submission_id == submission.id)
    if student:
        query = query.where(AssignmentTestCase.visibility == "public")
    case_schema = schemas.PublicCaseView if student else schemas.StaffCaseView
    cases = [case_schema.model_validate(dict(row)) for row in db.execute(query.order_by(TestExecution.position)).mappings()]
    return output(**values, cases=cases)
