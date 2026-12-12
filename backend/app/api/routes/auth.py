"""REST API endpoints for authentication, registration, profile, and logout."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    UserProfile,
)
from app.services.auth_service import (
    AuthConflictError,
    InvalidCredentialsError,
    RateLimitExceededError,
    authenticate_user,
    get_current_user,
    get_user_from_token,
    register_user,
    revoke_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest) -> AuthTokenResponse:
    """Register a new user account."""
    try:
        return register_user(payload)
    except AuthConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, request: Request) -> AuthTokenResponse:
    """Authenticate with email and password and receive a bearer token."""
    client_ip = request.client.host if request.client else "unknown"
    try:
        return authenticate_user(payload, client_ip=client_ip)
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


@router.get("/me", response_model=UserProfile)
def me(current_user: UserProfile = Depends(get_current_user)) -> UserProfile:
    """Return the currently authenticated user's profile."""
    return current_user


@router.post("/logout")
def logout(request: Request) -> dict[str, str]:
    """Revoke the current bearer session token."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        try:
            _, jti = get_user_from_token(token)
            revoke_session(jti)
        except ValueError:
            pass
    return {"status": "logged_out"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
    """Simulated password reset request (non-enumerating demo response)."""
    return {
        "status": "accepted",
        "message": (
            f"If an account exists for {payload.email}, a simulated demo reset "
            "instruction has been logged."
        ),
    }
