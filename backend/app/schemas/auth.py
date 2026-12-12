"""Pydantic schemas for authentication, registration, and role-based access."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

UserRole = Literal[
    "citizen",
    "emergency_coordinator",
    "shelter_admin",
    "rescue_volunteer",
]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


def _validate_password_complexity(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one digit")
    return password


class RegisterRequest(BaseModel):
    """Request body for registering a new user account."""

    email: str = Field(..., min_length=5, max_length=160)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)
    role: UserRole = "citizen"

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return stripped

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_complexity(value)

    @model_validator(mode="after")
    def check_password_match(self) -> RegisterRequest:
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm_password must match")
        return self


class LoginRequest(BaseModel):
    """Request body for authenticating a user."""

    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def check_login_email(cls, value: str) -> str:
        return _normalize_email(value)


class ForgotPasswordRequest(BaseModel):
    """Request body for simulated password reset initiation."""

    email: str = Field(..., min_length=3, max_length=160)

    @field_validator("email")
    @classmethod
    def check_forgot_email(cls, value: str) -> str:
        return _normalize_email(value)


class UserProfile(BaseModel):
    """Public user profile returned by auth endpoints."""

    id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    is_demo: bool
    created_at: str


class AuthTokenResponse(BaseModel):
    """Response returned on successful login or registration."""

    access_token: str
    token_type: str = "bearer"
    expires_at: str
    user: UserProfile
