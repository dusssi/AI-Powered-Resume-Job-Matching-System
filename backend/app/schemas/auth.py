from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _tidy_name(value: str) -> str:
    """Collapse whitespace so a name cannot be padded with blanks."""

    if isinstance(value, str):
        return " ".join(value.split())
    return value


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    # Length is enforced by the endpoint with a specific
    # 400 message; the schema only requires presence.
    password: str = Field(min_length=1, max_length=128)
    @field_validator("name")
    @classmethod
    def _name_must_not_be_blank(cls, value):
        return _tidy_name(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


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


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
