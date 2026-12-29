"""Pydantic schemas for authentication requests and safe session responses."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import validate_password_strength
from app.modules.users.schemas import UserPublic
from app.modules.workspaces.schemas import WorkspaceResponse


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=10, max_length=128)
    workspace_name: str | None = Field(default=None, min_length=2, max_length=120)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        return cleaned

    @field_validator("workspace_name")
    @classmethod
    def strip_workspace_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        validate_password_strength(value)
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshRequest(BaseModel):
    """Optional JSON body fallback for non-cookie API clients."""

    refresh_token: str | None = Field(default=None, min_length=16, max_length=256)


class AuthSessionResponse(BaseModel):
    """Returned on register/login/refresh. Raw refresh tokens are kept in HttpOnly cookies."""

    user: UserPublic
    workspaces: list[WorkspaceResponse]
    default_workspace: WorkspaceResponse | None = None
    access_token_expires_at: datetime
    token_type: str = "cookie"


class AuthMeResponse(BaseModel):
    user: UserPublic
    workspaces: list[WorkspaceResponse]


class LogoutResponse(BaseModel):
    status: str = "logged_out"
