"""A single-slot PostgreSQL queue consumer for supervised local execution."""

import logging
import signal
from dataclasses import dataclass
from datetime import timedelta
from threading import Event
from time import monotonic
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import SQLAlchemyError

from codementorai.api.errors import ApiError
from codementorai.assignments import runner
from codementorai.assignments.models import AssignmentTestCase
from codementorai.config import Settings
from codementorai.db.readiness import verify_readiness
from codementorai.db.session import Database
from codementorai.logging_config import configure_logging
from codementorai.diagnostics import service as diagnostics
from codementorai.diagnostics.models import Diagnosis
from codementorai.submissions.models import GradingJob, Submission, TestExecution
from codementorai.submissions.service import ACTIVE

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
LEASE_SECONDS = 300
BATCH_SECONDS = 260
EXECUTION_FAILURES = {"compile_error", "runtime_error", "timeout", "memory_limit"}


@dataclass(frozen=True)
class Claim:
    submission_id: UUID
    token: UUID
    language: str
    source_code: str
    cases: tuple[runner.Case, ...]


def fail_terminal(submission, now):
    submission.status = "failed"
    submission.completed_at = now
    submission.failure_code = "grading_unavailable"


def claim(database: Database) -> Claim | None:
    with database.session.begin() as db:
        now = db.scalar(select(func.clock_timestamp()))
        query = (
            select(GradingJob).join(Submission, GradingJob.submission_id == Submission.id)
            .where(GradingJob.available_at.is_not(None), or_(
                and_(Submission.status == "queued", GradingJob.available_at <= now),
                and_(Submission.status == "running", GradingJob.lease_until <= now),
            ))
            .order_by(GradingJob.available_at, GradingJob.submission_id)
            .limit(1).with_for_update(of=GradingJob, skip_locked=True)
        )
        job = db.scalar(query)
        if job is None:
            return None
        # Fresh read under the job lock guards queries whose joined status preceded another commit.
        submission = db.get(Submission, job.submission_id)
        if submission.status not in ACTIVE:
            return None
        if submission.status == "running" and (job.lease_until is None or job.lease_until > now):
            return None
        if submission.status == "queued" and (job.available_at is None or job.available_at > now):
            return None
        if job.attempts >= MAX_ATTEMPTS:
            fail_terminal(submission, now)
            job.claim_token = job.lease_until = job.available_at = None
            logger.warning("grading_expired_attempts")
            return None

        job.attempts += 1
        job.claim_token = uuid4()
        job.lease_until = now + timedelta(seconds=LEASE_SECONDS)
        submission.status = "running"
        cases = db.scalars(select(AssignmentTestCase).where(
            AssignmentTestCase.version_id == submission.version_id,
        ).order_by(AssignmentTestCase.position))
        snapshot = tuple(runner.Case(case.position, case.input, case.expected_output) for case in cases)
        return Claim(submission.id, job.claim_token, submission.language, submission.source_code, snapshot)


def grade(work: Claim) -> list[runner.Execution]:
    if not 1 <= len(work.cases) <= 20 or len(work.source_code) > 20000:
        raise runner.unavailable()
    deadline = monotonic() + BATCH_SECONDS
    outcomes = []
    for case in work.cases:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise runner.unavailable()
        outcomes.append(runner.execute_case(work.language, work.source_code, case, min(15, remaining)))
        if monotonic() >= deadline:
            raise runner.unavailable()
    return outcomes


def finish(database: Database, work: Claim, outcomes: list[runner.Execution] | None) -> bool:
    with database.session.begin() as db:
        job = db.get(GradingJob, work.submission_id, with_for_update=True)
        now = db.scalar(select(func.clock_timestamp()))
        if job is None or job.claim_token != work.token or job.lease_until is None or job.lease_until <= now:
            return False
        submission = db.get(Submission, work.submission_id)
        if submission.status != "running":
            return False
        job.claim_token = job.lease_until = None
        if outcomes is None:
            if job.attempts >= MAX_ATTEMPTS:
                fail_terminal(submission, now)
                job.available_at = None
            else:
                submission.status = "queued"
                job.available_at = now + timedelta(seconds=2 ** job.attempts)
            return True

        if [outcome.position for outcome in outcomes] != [case.position for case in work.cases] or not outcomes:
            raise ValueError("Grading outcome does not cover the claimed cases.")
        db.add_all(TestExecution(
            submission_id=submission.id, version_id=submission.version_id, position=result.position,
            verdict=result.status, stdout=result.stdout, stderr=result.stderr,
        ) for result in outcomes)
        passed = sum(result.status == "passed" for result in outcomes)
        submission.passed_tests = passed
        submission.failed_tests = len(outcomes) - passed
        submission.score = round(passed / len(outcomes) * 100, 2)
        submission.verdict = next(
            (result.status for result in outcomes if result.status in EXECUTION_FAILURES),
            "passed" if passed == len(outcomes) else "wrong_answer",
        )
        job.available_at = None
        submission.status = "completed"
        submission.completed_at = now
        db.add(Diagnosis(submission_id=submission.id, created_at=now))
        return True


def process_one(database: Database) -> bool:
    work = claim(database)
    if work is None:
        return False
    try:
        outcomes = grade(work)
    except ApiError:
        logger.warning("grading_runner_unavailable")
        outcomes = None
    accepted = finish(database, work, outcomes)
    logger.info("grading_attempt_finalized" if accepted else "grading_attempt_expired")
    return True


def consume(database: Database, stopped: Event, ml_enabled: bool = False) -> None:
    logger.info("grading_worker_started")
    try:
        while not stopped.is_set():
            try:
                graded = process_one(database)
                diagnosed = not stopped.is_set() and diagnostics.process_one(database, ml_enabled)
                if not graded and not diagnosed:
                    stopped.wait(0.5)
            except (SQLAlchemyError, ValueError) as exc:
                # Keep source, statement parameters and exception messages out of logs.
                logger.error("grading_worker_iteration_failed", extra={"error_type": type(exc).__name__})
                stopped.wait(2)
    finally:
        logger.info("grading_worker_stopped")


def main() -> int:
    settings = Settings()
    configure_logging(settings.log_level)
    stopped = Event()
    for kind in (signal.SIGTERM, signal.SIGINT):
        signal.signal(kind, lambda *_: stopped.set())
    database = Database(settings)
    try:
        verify_readiness(database, settings)
        consume(database, stopped, settings.ml_assistance_enabled)
    except Exception as exc:
        logger.error("grading_worker_failed", extra={"error_type": type(exc).__name__})
        return 1
    finally:
        database.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
