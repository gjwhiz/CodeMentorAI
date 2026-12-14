from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from codementorai.api.errors import ApiError, no_cache
from codementorai.assignments import runner, schemas, service
from codementorai.assignments.models import AssignmentTestCase, ReferenceSolution
from codementorai.auth.access import (
    DB, Principal, authenticated_user, check_role, lock_account_administration, require_roles,
)
from codementorai.auth.models import Role, User, utc_now
from codementorai.auth.sessions import audit

router = APIRouter(
    prefix="/classrooms/{classroom_id}/assignments", tags=["Assignments"],
    dependencies=[Depends(no_cache)],
)
Reader = Annotated[User, Depends(require_roles(Role.ADMIN, Role.TEACHER, Role.STUDENT))]
View = schemas.StudentVersion | schemas.StaffVersion
VERSION = "/{assignment_id}/versions/{version_id}"


def teacher(db, identity):
    lock_account_administration(db, shared=True)
    actor = authenticated_user(db, identity)
    check_role(actor, (Role.TEACHER,))
    return actor


@contextmanager
def edit(db, identity, classroom_id, assignment_id, version_id):
    with db.begin():
        actor = teacher(db, identity)
        assignment = service.writable_assignment(db, actor, classroom_id, assignment_id)
        version = service.draft(db, assignment, actor, version_id)
        yield actor, assignment, version


@router.post("", status_code=201)
def create(classroom_id: UUID, payload: schemas.CreateAssignment, db: DB, identity: Principal) -> schemas.StaffVersion:
    with db.begin():
        actor = teacher(db, identity)
        assignment, version = service.add_assignment(db, classroom_id, actor, payload)
        audit(db, "assignment_created", actor=actor.id, classroom=classroom_id)
        return service.view(db, actor, assignment, version)


@router.get("")
def listing(classroom_id: UUID, db: DB, actor: Reader,
            filters: Annotated[schemas.Listing, Query()]) -> list[schemas.AssignmentSummary]:
    return service.listing(db, actor, classroom_id, filters)


@router.get("/{assignment_id}")
def detail(classroom_id: UUID, assignment_id: UUID, db: DB, actor: Reader) -> View:
    assignment = service.load_assignment(db, actor, classroom_id, assignment_id)
    return service.view(db, actor, assignment, service.get_version(db, assignment, actor))


@router.get("/{assignment_id}/versions")
def versions(classroom_id: UUID, assignment_id: UUID, db: DB, actor: Reader,
             limit: Annotated[int, Query(ge=1, le=100)] = 50,
             offset: Annotated[int, Query(ge=0, le=10000)] = 0) -> list[schemas.AssignmentSummary]:
    assignment = service.load_assignment(db, actor, classroom_id, assignment_id)
    query = service.versions(assignment.id, published_only=actor.role == Role.STUDENT)
    # Keep version discovery small and omit grading details for both audiences.
    return [service.summary(assignment, version)
            for version in db.scalars(query.limit(limit).offset(offset))]


@router.get(VERSION)
def version_detail(classroom_id: UUID, assignment_id: UUID, version_id: UUID, db: DB, actor: Reader) -> View:
    assignment = service.load_assignment(db, actor, classroom_id, assignment_id)
    return service.view(db, actor, assignment, service.get_version(db, assignment, actor, version_id))


@router.patch(VERSION)
def update(classroom_id: UUID, assignment_id: UUID, version_id: UUID, payload: schemas.DraftUpdate,
           db: DB, identity: Principal) -> schemas.StaffVersion:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (actor, assignment, version):
        changes = payload.model_dump(exclude_unset=True, exclude={"tags"})
        language_changed = "language" in changes and changes["language"] != version.language
        if language_changed and service.references(db, version.id):
            raise service.conflict("version_language_locked", "Remove reference solutions before changing language.")
        for field, value in changes.items():
            setattr(version, field, value)
        if payload.tags is not None:
            service.set_tags(db, version.id, payload.tags)
        service.touch(assignment, version, invalidate=language_changed)
        return service.view(db, actor, assignment, version)


def write_case(db, assignment, version, payload, case=None):
    existing = db.scalar(select(AssignmentTestCase).where(
        AssignmentTestCase.version_id == version.id, AssignmentTestCase.position == payload.position,
    ))
    if existing is not None and existing is not case:
        raise service.conflict("test_position_taken", "A test case already occupies this position.")
    if case is None:
        case = AssignmentTestCase(version_id=version.id)
        db.add(case)
    for field, value in payload.model_dump().items():
        setattr(case, field, value)
    service.touch(assignment, version)
    db.flush()
    return schemas.TestCaseView.model_validate(case)


@router.post(VERSION + "/tests", status_code=201)
def create_test(classroom_id: UUID, assignment_id: UUID, version_id: UUID, payload: schemas.TestCaseInput,
                db: DB, identity: Principal) -> schemas.TestCaseView:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, assignment, version):
        return write_case(db, assignment, version, payload)


@router.put(VERSION + "/tests/{test_id}")
def update_test(classroom_id: UUID, assignment_id: UUID, version_id: UUID, test_id: UUID,
                payload: schemas.TestCaseInput, db: DB, identity: Principal) -> schemas.TestCaseView:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, assignment, version):
        return write_case(db, assignment, version, payload, service.child(db, AssignmentTestCase, version.id, test_id))


@router.delete(VERSION + "/tests/{test_id}", status_code=204)
def delete_test(classroom_id: UUID, assignment_id: UUID, version_id: UUID, test_id: UUID,
                db: DB, identity: Principal) -> None:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, assignment, version):
        db.delete(service.child(db, AssignmentTestCase, version.id, test_id))
        service.touch(assignment, version)


@router.post(VERSION + "/references", status_code=201)
def create_reference(classroom_id: UUID, assignment_id: UUID, version_id: UUID, payload: schemas.ReferenceInput,
                     db: DB, identity: Principal) -> schemas.ReferenceView:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, assignment, version):
        slots = {ref.slot for ref in service.references(db, version.id)}
        slot = next((slot for slot in range(1, 4) if slot not in slots), None)
        if slot is None:
            raise service.conflict("reference_limit", "This version already has three reference solutions.")
        reference = ReferenceSolution(version_id=version.id, language=version.language, slot=slot,
                                      source_code=payload.source_code)
        db.add(reference)
        service.touch(assignment, version)
        db.flush()
        return service.reference_view(reference, version.generation)


@router.put(VERSION + "/references/{reference_id}")
def update_reference(classroom_id: UUID, assignment_id: UUID, version_id: UUID, reference_id: UUID,
                     payload: schemas.ReferenceInput, db: DB, identity: Principal) -> schemas.ReferenceView:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, assignment, version):
        reference = service.child(db, ReferenceSolution, version.id, reference_id)
        reference.source_code = payload.source_code
        service.touch(assignment, version)
        return service.reference_view(reference, version.generation)


@router.delete(VERSION + "/references/{reference_id}", status_code=204)
def delete_reference(classroom_id: UUID, assignment_id: UUID, version_id: UUID, reference_id: UUID,
                     db: DB, identity: Principal) -> None:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, assignment, version):
        db.delete(service.child(db, ReferenceSolution, version.id, reference_id))
        service.touch(assignment, version)


@router.post(VERSION + "/validate")
def validate(classroom_id: UUID, assignment_id: UUID, version_id: UUID,
             db: DB, identity: Principal) -> schemas.ValidationResult:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (_, _, version):
        cases = tuple(runner.Case(case.position, case.input, case.expected_output)
                      for case in service.cases(db, version.id))
        refs = tuple(runner.Reference(ref.id, ref.source_code) for ref in service.references(db, version.id))
        generation, language = version.generation, version.language
        if not cases or not refs:
            raise service.conflict("validation_incomplete", "Add tests and reference solutions before validation.")
    if not runner.VALIDATION_SLOTS.acquire(blocking=False):
        raise ApiError(429, "validation_busy", "Reference validation is busy.", {"Retry-After": "2"})
    try:
        results = runner.validate(language, cases, refs)
        with edit(db, identity, classroom_id, assignment_id, version_id) as (actor, assignment, version):
            if version.generation != generation:
                raise service.conflict("validation_stale", "The grading configuration changed. Validate again.")
            by_id = {ref.id: ref for ref in service.references(db, version.id)}
            now = utc_now()
            for result in results:
                ref = by_id[result.reference_id]
                ref.validation_status = result.validation_status
                ref.validated_at = now
                ref.validated_generation = generation
            audit(db, "assignment_validated", actor=actor.id, classroom=classroom_id)
        return schemas.ValidationResult(configuration_generation=generation, references=results)
    finally:
        runner.VALIDATION_SLOTS.release()


@router.post(VERSION + "/publish")
def publish(classroom_id: UUID, assignment_id: UUID, version_id: UUID,
            db: DB, identity: Principal) -> schemas.StaffVersion:
    with edit(db, identity, classroom_id, assignment_id, version_id) as (actor, assignment, version):
        if ({case.visibility for case in service.cases(db, version.id)} != {"public", "hidden"} or
                not any(ref.validated_generation == version.generation and ref.validation_status == "passed"
                        for ref in service.references(db, version.id))):
            raise service.conflict("publication_requirements",
                                   "Publishing requires public and hidden tests and a current passing reference.")
        version.published_at = utc_now()
        service.touch(assignment, version, invalidate=False)
        audit(db, "assignment_published", actor=actor.id, classroom=classroom_id)
        return service.view(db, actor, assignment, version)


@router.post(VERSION + "/fork", status_code=201)
def fork(classroom_id: UUID, assignment_id: UUID, version_id: UUID, db: DB,
         identity: Principal) -> schemas.StaffVersion:
    with db.begin():
        actor = teacher(db, identity)
        assignment = service.writable_assignment(db, actor, classroom_id, assignment_id)
        source = service.get_version(db, assignment, actor, version_id)
        version = service.clone(db, assignment, source)
        audit(db, "assignment_forked", actor=actor.id, classroom=classroom_id)
        return service.view(db, actor, assignment, version)


@router.post("/{assignment_id}/archive")
def archive(classroom_id: UUID, assignment_id: UUID, db: DB, identity: Principal) -> schemas.AssignmentSummary:
    with db.begin():
        actor = teacher(db, identity)
        service.writable_classroom(db, actor, classroom_id)
        assignment = service.load_assignment(db, actor, classroom_id, assignment_id)
        if assignment.archived_at is None:
            assignment.archived_at = utc_now()
            audit(db, "assignment_archived", actor=actor.id, classroom=classroom_id)
        return service.summary(assignment, service.get_version(db, assignment, actor))
