from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from ..models.user import ROLE_CANDIDATE, ROLE_RECRUITER


def _tidy_name(value: str) -> str:
    """Collapse whitespace so a name cannot be padded with blanks."""

    if isinstance(value, str):
        return " ".join(value.split())
    return value


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    # Length is enforced by the endpoint with a specific
    # 400 message; the schema only requires presence.
    password: str = Field(min_length=1, max_length=128)
    # Optional at registration; defaults to ``candidate`` when omitted
    # or blank. Unknown roles are rejected rather than silently mapped.
    role: Literal[ROLE_CANDIDATE, ROLE_RECRUITER] | None = None
    recruiter_invitation: str | None = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def _name_must_not_be_blank(cls, value):
        return _tidy_name(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class AuthUserOut(BaseModel):
    """The authenticated identity returned to the frontend."""

    user_id: int
    name: str
    email: str
    role: str


class RegisterResponse(BaseModel):
    message: str
    user: AuthUserOut


class LoginResponse(BaseModel):
    message: str
    user: AuthUserOut
    access_token: str
    token_type: str
