import re
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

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
    is_active: bool | None = None

    _email = field_validator("email")(_check_email)

    @field_validator("password")
    @classmethod
    def _password(cls, v: str | None) -> str | None:
        if v is not None:
            validate_password_strength(v)
        return v


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str
    email: str | None
    is_active: bool
    roles: list[str]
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
