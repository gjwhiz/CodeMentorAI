from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response

from codementorai.api.errors import no_cache
from codementorai.assignments.models import Assignment
from codementorai.auth.access import DB, Principal, authenticated_user, check_role, lock_account_administration, require_roles
from codementorai.auth.models import Role, User
from codementorai.submissions import schemas, service
from codementorai.submissions.models import Submission

router = APIRouter(prefix="/submissions", tags=["Submissions"], dependencies=[Depends(no_cache)])
Reader = Annotated[User, Depends(require_roles(Role.STUDENT, Role.TEACHER, Role.ADMIN))]
View = schemas.StaffSubmissionView | schemas.SubmissionView
Results = schemas.StaffSubmissionResults | schemas.SubmissionResults


@router.post("", status_code=202)
def create(payload: schemas.SubmissionInput, response: Response, db: DB, identity: Principal,
           key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9._-]{1,80}$")]) -> schemas.SubmissionView:
    with db.begin():
        lock_account_administration(db, shared=True)
        student = authenticated_user(db, identity)
        check_role(student, (Role.STUDENT,))
        submission = service.accept(db, student, payload, key)
        response.headers["Location"] = f"/api/v1/submissions/{submission.id}"
        return schemas.SubmissionView.model_validate(submission)


@router.get("")
def listing(db: DB, actor: Reader, assignment_id: UUID | None = None,
            classroom_id: UUID | None = None,
            limit: Annotated[int, Query(ge=1, le=100)] = 50,
            offset: Annotated[int, Query(ge=0, le=10000)] = 0) -> list[View]:
    query = service.selection(actor)
    if classroom_id is not None:
        query = query.where(Assignment.classroom_id == classroom_id)
    if assignment_id is not None:
        query = query.where(Submission.assignment_id == assignment_id)
    page = query.order_by(Submission.created_at.desc(), Submission.id).limit(limit).offset(offset)
    return [service.view(actor, submission) for submission in db.scalars(page)]


def scoped(db: DB, actor: Reader, submission_id: UUID) -> Submission:
    submission = db.scalar(service.selection(actor).where(Submission.id == submission_id))
    if submission is None:
        raise service.missing()
    return submission


@router.get("/{submission_id}")
def status(submission_id: UUID, db: DB, actor: Reader) -> View:
    return service.view(actor, scoped(db, actor, submission_id))


@router.get("/{submission_id}/results")
def results(submission_id: UUID, db: DB, actor: Reader) -> Results:
    return service.results(db, actor, scoped(db, actor, submission_id))


@router.get("/{submission_id}/source")
def source(submission_id: UUID, db: DB, actor: Reader) -> schemas.SubmittedSource:
    submission = scoped(db, actor, submission_id)
    return schemas.SubmittedSource(language=submission.language, source_code=submission.source_code)
