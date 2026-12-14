from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator,
)

from codementorai.api.validation import MAX_OFFSET, multiline, single_line

Language = Literal["python", "c"]
Difficulty = Literal["beginner", "intermediate", "advanced"]
Visibility = Literal["public", "hidden"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160),
                  AfterValidator(single_line)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000),
                        AfterValidator(multiline)]
Note = Annotated[str, Field(max_length=4000), AfterValidator(multiline)]
Code = Annotated[str, Field(max_length=20000), AfterValidator(multiline)]
FixtureText = Annotated[str, Field(max_length=8000), AfterValidator(multiline)]
Tag = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Metadata(Input):
    title: Title
    description: Description
    language: Language
    difficulty: Difficulty = "beginner"
    learning_objectives: Note = ""
    input_format: Note = ""
    output_format: Note = ""
    constraints: Note = ""
    starter_code: Code | None = None
    deadline: AwareDatetime | None = None


class DraftUpdate(Input):
    title: Title | None = None
    description: Description | None = None
    language: Language | None = None
    difficulty: Difficulty | None = None
    learning_objectives: Note | None = None
    input_format: Note | None = None
    output_format: Note | None = None
    constraints: Note | None = None
    starter_code: Code | None = None
    deadline: AwareDatetime | None = None
    tags: list[Tag] | None = Field(None, max_length=12)

    @model_validator(mode="after")
    def validate_patch(self):
        for field, value in self.model_dump(exclude_unset=True).items():
            if value is None and field not in {"starter_code", "deadline"}:
                raise ValueError("Only starter_code and deadline may be null.")
        if self.tags is not None and len(set(self.tags)) != len(self.tags):
            raise ValueError("Concept tags must be unique.")
        return self


class CreateAssignment(Metadata):
    tags: list[Tag] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def unique_tags(self):
        if len(set(self.tags)) != len(self.tags):
            raise ValueError("Concept tags must be unique.")
        return self


class TestCaseInput(Input):
    position: int = Field(ge=1, le=20)
    visibility: Visibility
    input: FixtureText
    expected_output: FixtureText


class ReferenceInput(Input):
    source_code: Code

    @model_validator(mode="after")
    def nonempty(self):
        if not self.source_code.strip():
            raise ValueError("Reference source must contain code.")
        return self


class Listing(Input):
    q: Annotated[str, Field(max_length=120), AfterValidator(single_line)] = ""
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0, le=MAX_OFFSET)
    archived: bool | None = None


class PublicExample(BaseModel):
    position: int
    input: str
    expected_output: str


class TestCaseView(TestCaseInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class ReferenceView(BaseModel):
    id: UUID
    language: Language
    source_code: str
    validation_status: Literal["pending", "passed", "failed"]
    validated_at: datetime | None


class AssignmentSummary(BaseModel):
    id: UUID
    version_id: UUID
    classroom_id: UUID
    title: str
    number: int
    status: Literal["draft", "published", "archived"]
    language: Language
    difficulty: Difficulty
    deadline: datetime | None
    archived_at: datetime | None
    published_at: datetime | None


class StudentVersion(AssignmentSummary):
    description: str
    learning_objectives: str
    input_format: str
    output_format: str
    constraints: str
    starter_code: str | None
    tags: list[str]
    public_examples: list[PublicExample]
    created_at: datetime
    updated_at: datetime


class StaffVersion(StudentVersion):
    created_by_id: UUID
    configuration_generation: int
    test_cases: list[TestCaseView]
    references: list[ReferenceView]


class CaseResult(BaseModel):
    position: int
    status: Literal["passed", "wrong_answer", "compile_error", "runtime_error", "timeout"]


class ReferenceResult(BaseModel):
    reference_id: UUID
    validation_status: Literal["passed", "failed"]
    cases: list[CaseResult]


class ValidationResult(BaseModel):
    configuration_generation: int
    references: list[ReferenceResult]
