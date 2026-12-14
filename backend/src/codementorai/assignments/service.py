from uuid import UUID

from sqlalchemy import delete, select, true
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from codementorai.api.errors import ApiError
from codementorai.assignments import schemas
from codementorai.assignments.models import (
    Assignment, AssignmentConcept, AssignmentTestCase, AssignmentVersion, ConceptTag, ReferenceSolution,
)
from codementorai.auth.models import Role, User, utc_now
from codementorai.classrooms.service import get_classroom, require_open


def missing() -> ApiError:
    return ApiError(404, "assignment_resource_not_found", "Assignment resource not found.")


def conflict(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


def load_assignment(db: Session, actor: User, classroom_id: UUID, assignment_id: UUID):
    get_classroom(db, actor, classroom_id)
    assignment = db.scalar(select(Assignment).where(
        Assignment.id == assignment_id, Assignment.classroom_id == classroom_id,
    ))
    if assignment is None:
        raise missing()
    return assignment


def writable_classroom(db: Session, actor: User, classroom_id: UUID):
    classroom = get_classroom(db, actor, classroom_id, lock=True)
    require_open(classroom)
    return classroom


def writable_assignment(db: Session, actor: User, classroom_id: UUID, assignment_id: UUID):
    # Classroom row coordinates with archival and serializes its assignment writes.
    writable_classroom(db, actor, classroom_id)
    assignment = load_assignment(db, actor, classroom_id, assignment_id)
    if assignment.archived_at is not None:
        raise conflict("assignment_archived", "Assignment is archived.")
    return assignment


def versions(assignment_id: UUID, *, published_only: bool = False):
    query = select(AssignmentVersion).where(AssignmentVersion.assignment_id == assignment_id)
    if published_only:
        query = query.where(AssignmentVersion.published_at.is_not(None))
    return query.order_by(AssignmentVersion.number.desc())


def get_version(db: Session, assignment: Assignment, actor: User, version_id: UUID | None = None):
    query = versions(assignment.id, published_only=actor.role == Role.STUDENT)
    if version_id is not None:
        query = query.where(AssignmentVersion.id == version_id)
    version = db.scalar(query.limit(1))
    if version is None:
        raise missing()
    return version


def draft(db: Session, assignment: Assignment, actor: User, version_id: UUID):
    version = get_version(db, assignment, actor, version_id)
    if version.published_at is not None:
        raise conflict("version_published", "Published versions are immutable.")
    return version


def touch(assignment: Assignment, version: AssignmentVersion, *, invalidate: bool = True):
    now = utc_now()
    assignment.updated_at = version.updated_at = now
    if invalidate:
        version.generation += 1


def cases(db: Session, version_id: UUID, *, public_only: bool = False):
    query = select(AssignmentTestCase).where(AssignmentTestCase.version_id == version_id)
    if public_only:
        query = query.where(AssignmentTestCase.visibility == "public")
    return db.scalars(query.order_by(AssignmentTestCase.position)).all()


def references(db: Session, version_id: UUID):
    return db.scalars(select(ReferenceSolution).where(ReferenceSolution.version_id == version_id)
                      .order_by(ReferenceSolution.slot)).all()


def tags(db: Session, version_id: UUID):
    return list(db.scalars(select(AssignmentConcept.tag).where(AssignmentConcept.version_id == version_id)
                           .order_by(AssignmentConcept.position)))


def set_tags(db: Session, version_id: UUID, names: list[str]):
    db.execute(delete(AssignmentConcept).where(AssignmentConcept.version_id == version_id))
    if names:
        db.execute(insert(ConceptTag).values([{"name": name} for name in sorted(names)])
                   .on_conflict_do_nothing(index_elements=[ConceptTag.name]))
        db.add_all(AssignmentConcept(version_id=version_id, tag=tag, position=position)
                   for position, tag in enumerate(names, 1))


def summary(assignment, version):
    status = "archived" if assignment.archived_at else "published" if version.published_at else "draft"
    return schemas.AssignmentSummary(
        id=assignment.id, version_id=version.id, classroom_id=assignment.classroom_id, status=status, archived_at=assignment.archived_at,
        **{field: getattr(version, field) for field in (
            "number", "title", "language", "difficulty", "deadline", "published_at",
        )},
    )


def listing(db: Session, actor: User, classroom_id: UUID, filters: schemas.Listing):
    get_classroom(db, actor, classroom_id)
    # Select the visible head before applying search, so drafts never affect student results.
    visible = versions(Assignment.id, published_only=actor.role == Role.STUDENT)
    head = visible.correlate(Assignment).limit(1).lateral()
    version = aliased(AssignmentVersion, head)
    query = select(Assignment, version).join(head, true()).where(Assignment.classroom_id == classroom_id)
    if filters.archived is not None:
        query = query.where(Assignment.archived_at.is_not(None) if filters.archived else Assignment.archived_at.is_(None))
    if filters.q:
        query = query.where(version.title.icontains(filters.q, autoescape=True))
    query = query.order_by(Assignment.created_at.desc(), Assignment.id).offset(filters.offset).limit(filters.limit)
    return [summary(assignment, current) for assignment, current in db.execute(query)]


def reference_view(reference: ReferenceSolution, generation: int) -> schemas.ReferenceView:
    current = reference.validated_generation == generation
    return schemas.ReferenceView(id=reference.id, language=reference.language, source_code=reference.source_code,
                                 validation_status=reference.validation_status if current else "pending",
                                 validated_at=reference.validated_at if current else None)


def view(db: Session, actor: User, assignment: Assignment, version: AssignmentVersion):
    student = actor.role == Role.STUDENT
    test_cases = cases(db, version.id, public_only=student)
    values = summary(assignment, version).model_dump()
    values.update({field: getattr(version, field) for field in (
        "description", "learning_objectives", "input_format", "output_format", "constraints",
        "starter_code", "created_at", "updated_at",
    )})
    values.update(tags=tags(db, version.id), public_examples=[
        schemas.PublicExample(position=case.position, input=case.input, expected_output=case.expected_output)
        for case in test_cases if case.visibility == "public"
    ])
    if student:
        return schemas.StudentVersion(**values)
    return schemas.StaffVersion(
        **values, created_by_id=assignment.created_by_id, configuration_generation=version.generation,
        test_cases=[schemas.TestCaseView.model_validate(case) for case in test_cases],
        references=[reference_view(reference, version.generation) for reference in references(db, version.id)],
    )


def child(db: Session, model, version_id: UUID, child_id: UUID):
    record = db.scalar(select(model).where(model.id == child_id, model.version_id == version_id))
    if record is None:
        raise missing()
    return record


def add_assignment(db: Session, classroom_id: UUID, actor: User, payload: schemas.CreateAssignment):
    writable_classroom(db, actor, classroom_id)
    assignment = Assignment(classroom_id=classroom_id, created_by_id=actor.id)
    db.add(assignment)
    db.flush()
    version = AssignmentVersion(assignment_id=assignment.id, number=1, **payload.model_dump(exclude={"tags"}))
    db.add(version)
    db.flush()
    set_tags(db, version.id, payload.tags)
    return assignment, version


def clone(db: Session, assignment: Assignment, source: AssignmentVersion):
    head = db.scalar(versions(assignment.id).limit(1))
    if source.published_at is None or head.published_at is None:
        raise conflict("draft_unavailable", "Choose a published version when no open draft exists.")
    version = AssignmentVersion(
        assignment_id=assignment.id, number=head.number + 1,
        **{field: getattr(source, field) for field in schemas.Metadata.model_fields},
    )
    db.add(version)
    db.flush()
    set_tags(db, version.id, tags(db, source.id))
    db.add_all(AssignmentTestCase(
        version_id=version.id, position=case.position, visibility=case.visibility,
        input=case.input, expected_output=case.expected_output,
    ) for case in cases(db, source.id))
    db.add_all(ReferenceSolution(
        version_id=version.id, language=version.language, slot=reference.slot, source_code=reference.source_code,
    ) for reference in references(db, source.id))
    touch(assignment, version, invalidate=False)
    db.flush()
    return version
