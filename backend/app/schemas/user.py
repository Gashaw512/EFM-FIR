import re
import uuid
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.security import validate_password_strength

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME = re.compile(r"^[a-z0-9._-]{3,100}$")


def _check_email(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    v = v.strip().lower()
    if not _EMAIL.match(v):
        raise ValueError("Invalid email address")
    return v


class UserBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: str | None = None

    _email = field_validator("email")(_check_email)


class UserCreate(UserBase):
    username: str
    password: str
    roles: list[str] = Field(min_length=1)
    user_category: Literal["EFM", "DEPARTMENT"] = "EFM"
    department_id: uuid.UUID | None = None
    is_active: bool = True

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip().lower()
        if not _USERNAME.match(v):
            raise ValueError("Username must be 3-100 characters: lower-case letters, digits, dot, underscore or hyphen")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = None
    password: str | None = None  # optional administrative reset
    roles: list[str] | None = Field(default=None, min_length=1)
    user_category: Literal["EFM", "DEPARTMENT"] | None = None
    department_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, min_length=5, max_length=500)
    is_active: bool | None = None

    _email = field_validator("email")(_check_email)

    @field_validator("password")
    @classmethod
    def _password(cls, v: str | None) -> str | None:
        if v is not None:
            validate_password_strength(v)
        return v

    @field_validator("reason", mode="before")
    @classmethod
    def _reason(cls, value: str | None) -> str | None:
        return value.strip() if isinstance(value, str) else value


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str
    email: str | None
    is_active: bool
    roles: list[str]
    user_category: Literal["EFM", "DEPARTMENT"] | None = None
    department_ids: list[uuid.UUID] = Field(default_factory=list)
    department_names: list[str] = Field(default_factory=list)
    created_at: datetime
    last_login_at: datetime | None


class UserPage(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int


class RoleOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    category: Literal["EFM", "DEPARTMENT"]
    is_active: bool
    is_system: bool
    permissions: list[str] = Field(default_factory=list)


class PermissionOut(BaseModel):
    code: str
    description: str


class RoleCreate(BaseModel):
    name: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9 ._-]*$")
    description: str | None = Field(default=None, max_length=255)
    category: Literal["EFM", "DEPARTMENT"]
    permissions: list[str] = Field(min_length=1, max_length=50)

    @field_validator("name", "description", mode="before")
    @classmethod
    def _trim(cls, value):
        return value.strip() if isinstance(value, str) else value


class RoleUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=255)
    permissions: list[str] | None = Field(default=None, min_length=1, max_length=50)
    is_active: bool | None = None
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("description", "reason", mode="before")
    @classmethod
    def _trim(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_change(self):
        changed_fields = self.model_fields_set - {"reason"}
        if not changed_fields or all(getattr(self, field) is None for field in changed_fields):
            raise ValueError("At least one role field must be changed")
        return self


class DepartmentChoice(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    # The user-administration selector filters to active departments. Keep this
    # field in the response contract rather than silently stripping it.
    is_active: bool
