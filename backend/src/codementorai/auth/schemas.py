from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from email_validator import validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, StringConstraints
from pydantic import model_validator

from codementorai.api.validation import secret_text, single_line
from codementorai.auth.models import Role


def normalise_email(value: str) -> str:
    result = validate_email(value, check_deliverability=False, allow_smtputf8=False)
    assert result.ascii_email is not None
    return result.ascii_email.lower()


Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=254), AfterValidator(single_line), AfterValidator(normalise_email)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120), AfterValidator(single_line)]
MIN_NEW_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
Password = Annotated[SecretStr, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH), AfterValidator(secret_text)]
NewPassword = Annotated[
    SecretStr, Field(min_length=MIN_NEW_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH), AfterValidator(secret_text)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Login(Input):
    email: Email
    password: Password


class ChangePassword(Input):
    current_password: Password
    new_password: NewPassword


class ResetPassword(Input):
    temporary_password: NewPassword


class CreateUser(ResetPassword):
    full_name: FullName
    email: Email
    role: Role


class PatchUser(Input):
    full_name: FullName | None = None
    email: Email | None = None
    role: Role | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_dump(exclude_unset=True)
        if not changes or any(value is None for value in changes.values()):
            raise ValueError("Supply at least one non-null field")
        return self


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    role: Role
    is_active: bool
    must_change_password: bool
    created_at: datetime
    updated_at: datetime


class AccessView(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    must_change_password: bool
