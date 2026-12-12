from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, StringConstraints, model_validator

from codementorai.api.validation import MAX_OFFSET, multiline, secret_text, single_line
from codementorai.auth.schemas import Input

ShortName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120), AfterValidator(single_line)]
Semester = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40), AfterValidator(single_line)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000), AfterValidator(multiline)]
AcademicYear = Annotated[int, Field(strict=True, ge=1900, le=2200)]


class CreateClassroom(Input):
    teacher_id: UUID | None = None
    name: ShortName
    subject: ShortName
    description: Description | None = None
    semester: Semester
    academic_year: AcademicYear


class UpdateClassroom(Input):
    name: ShortName | None = None
    subject: ShortName | None = None
    description: Description | None = None
    semester: Semester | None = None
    academic_year: AcademicYear | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_dump(exclude_unset=True)
        if not changes or any(value is None for field, value in changes.items() if field != "description"):
            raise ValueError("Supply at least one valid classroom field")
        return self


class ListFilters(Input):
    q: ShortName | None = None
    offset: int = Field(default=0, ge=0, le=MAX_OFFSET)
    limit: int = Field(default=50, ge=1, le=100)


class ClassroomFilters(ListFilters):
    archived: bool | None = None


class MemberFilters(ListFilters):
    include_removed: bool = False


class ClassroomView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    teacher_id: UUID
    name: str
    subject: str
    description: str | None
    semester: str
    academic_year: int
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class EnrolStudent(Input):
    student_id: UUID


class MembershipView(BaseModel):
    id: UUID
    classroom_id: UUID
    student_id: UUID
    student_name: str
    student_email: str
    student_is_active: bool
    enrolled_by_id: UUID
    enrolled_at: datetime
    removed_by_id: UUID | None
    removed_at: datetime | None


class GenerateJoinCode(Input):
    expires_in_hours: int = Field(default=24, strict=True, ge=1, le=168)


class JoinClassroom(Input):
    code: Annotated[SecretStr, Field(min_length=1, max_length=64), AfterValidator(secret_text)]


class JoinCodeView(BaseModel):
    code: str
    expires_at: datetime
