"""Authentication, session management, rate limiting, and RBAC dependencies."""

from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.database import get_connection, utc_now_iso
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserProfile,
    UserRole,
)


class AuthConflictError(ValueError):
    """Raised when registering an already-existing email."""


class InvalidCredentialsError(ValueError):
    """Raised on invalid email or password."""


class RateLimitExceededError(ValueError):
    """Raised when login attempts exceed the configured threshold."""


def _row_to_user_profile(row: sqlite3.Row) -> UserProfile:
    return UserProfile(
        id=row["id"],
        email=row["email"],
        full_name=row["full_name"],
        role=row["role"],
        is_active=bool(row["is_active"]),
        is_demo=bool(row["is_demo"]),
        created_at=row["created_at"],
    )


def register_user(payload: RegisterRequest) -> AuthTokenResponse:
    """Register a new user account and open an authenticated session."""
    if payload.role not in ("citizen", "rescue_volunteer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is restricted to citizen and rescue_volunteer roles.",
        )
    now = utc_now_iso()
    pw_hash = hash_password(payload.password)

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE email = ?", (payload.email,)
        ).fetchone()
        if existing is not None:
            raise AuthConflictError("An account with this email already exists")

        cursor = conn.execute(
            """
            INSERT INTO users (
                email, full_name, password_hash, role, is_active, is_demo, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, 1, 0, ?, ?)
            """,
            (payload.email, payload.full_name, pw_hash, payload.role, now, now),
        )
        user_id = int(cursor.lastrowid)
        jti = secrets.token_hex(16)
        token, expires_at = create_access_token(
            user_id=user_id,
            email=payload.email,
            role=payload.role,
            jti=jti,
        )
        conn.execute(
            """
            INSERT INTO user_sessions (jti, user_id, expires_at, revoked, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (jti, user_id, expires_at, now),
        )
        conn.commit()
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=_row_to_user_profile(user_row),
    )


def _check_and_record_rate_limit(
    conn: sqlite3.Connection,
    attempt_key: str,
    *,
    success: bool,
) -> None:
    now = datetime.now(timezone.utc)
    row = conn.execute(
        "SELECT * FROM login_attempts WHERE attempt_key = ?", (attempt_key,)
    ).fetchone()

    if success:
        if row is not None:
            conn.execute(
                "DELETE FROM login_attempts WHERE attempt_key = ?", (attempt_key,)
            )
        return

    window_seconds = settings.login_rate_limit_window_seconds
    max_attempts = settings.login_rate_limit_attempts

    if row is not None and row["locked_until"]:
        locked_until = datetime.fromisoformat(row["locked_until"])
        if now < locked_until:
            raise RateLimitExceededError(
                "Too many failed login attempts. Please wait before trying again."
            )

    if row is None:
        conn.execute(
            """
            INSERT INTO login_attempts (attempt_key, failed_count, window_start, locked_until)
            VALUES (?, 1, ?, NULL)
            """,
            (attempt_key, now.isoformat()),
        )
        return

    window_start = datetime.fromisoformat(row["window_start"])
    if (now - window_start).total_seconds() > window_seconds:
        conn.execute(
            """
            UPDATE login_attempts
            SET failed_count = 1, window_start = ?, locked_until = NULL
            WHERE attempt_key = ?
            """,
            (now.isoformat(), attempt_key),
        )
        return

    new_count = row["failed_count"] + 1
    locked_until_iso = (
        (now + timedelta(seconds=window_seconds)).isoformat()
        if new_count >= max_attempts
        else None
    )
    conn.execute(
        """
        UPDATE login_attempts
        SET failed_count = ?, locked_until = ?
        WHERE attempt_key = ?
        """,
        (new_count, locked_until_iso, attempt_key),
    )
    if locked_until_iso is not None:
        raise RateLimitExceededError(
            "Too many failed login attempts. Account temporarily rate-limited."
        )


def authenticate_user(payload: LoginRequest, client_ip: str = "unknown") -> AuthTokenResponse:
    """Authenticate user credentials with rate-limiting and issue a session token."""
    attempt_key = f"{payload.email}:{client_ip}"
    now = datetime.now(timezone.utc)

    with get_connection() as conn:
        rate_row = conn.execute(
            "SELECT * FROM login_attempts WHERE attempt_key = ?", (attempt_key,)
        ).fetchone()
        if rate_row is not None and rate_row["locked_until"]:
            if now < datetime.fromisoformat(rate_row["locked_until"]):
                raise RateLimitExceededError(
                    "Too many failed login attempts. Please wait before trying again."
                )

        user_row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (payload.email,)
        ).fetchone()

        if (
            user_row is None
            or not bool(user_row["is_active"])
            or not verify_password(payload.password, user_row["password_hash"])
        ):
            try:
                _check_and_record_rate_limit(conn, attempt_key, success=False)
            finally:
                conn.commit()
            raise InvalidCredentialsError("Invalid email or password")

        _check_and_record_rate_limit(conn, attempt_key, success=True)

        ttl = (
            settings.auth_token_ttl_minutes * 3
            if payload.remember_me
            else settings.auth_token_ttl_minutes
        )
        jti = secrets.token_hex(16)
        token, expires_at = create_access_token(
            user_id=user_row["id"],
            email=user_row["email"],
            role=user_row["role"],
            jti=jti,
            ttl_minutes=ttl,
        )
        now_iso = now.isoformat()
        conn.execute(
            """
            INSERT INTO user_sessions (jti, user_id, expires_at, revoked, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (jti, user_row["id"], expires_at, now_iso),
        )
        conn.commit()

    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=_row_to_user_profile(user_row),
    )


def get_user_from_token(token: str) -> tuple[UserProfile, str]:
    """Validate bearer token and active SQLite session; return (UserProfile, jti)."""
    claims = decode_access_token(token)
    jti = str(claims.get("jti", ""))
    user_id = int(str(claims.get("sub", "0")))

    with get_connection() as conn:
        session_row = conn.execute(
            "SELECT * FROM user_sessions WHERE jti = ? AND user_id = ?",
            (jti, user_id),
        ).fetchone()
        if session_row is None or bool(session_row["revoked"]):
            raise ValueError("Session has been revoked or does not exist")

        if datetime.now(timezone.utc) >= datetime.fromisoformat(session_row["expires_at"]):
            raise ValueError("Session has expired")

        user_row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if user_row is None or not bool(user_row["is_active"]):
            raise ValueError("User account is inactive or missing")

    return _row_to_user_profile(user_row), jti


def revoke_session(jti: str) -> None:
    """Revoke an active session token."""
    with get_connection() as conn:
        conn.execute("UPDATE user_sessions SET revoked = 1 WHERE jti = ?", (jti,))
        conn.commit()


def _extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format",
        )
    return parts[1].strip()


def get_current_user(request: Request) -> UserProfile:
    """Require a valid authenticated user."""
    token = _extract_bearer_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        user, _ = get_user_from_token(token)
        return user
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


def get_optional_user(request: Request) -> UserProfile | None:
    """Return authenticated user if Bearer header is present, or None if omitted.

    If a Bearer header IS provided, it is strictly validated (invalid/expired -> 401).
    """
    token = _extract_bearer_token(request)
    if not token:
        return None
    try:
        user, _ = get_user_from_token(token)
        return user
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


def require_roles(*allowed_roles: UserRole, allow_anonymous: bool = False):
    """Enforce backend RBAC when authenticated (and optionally require auth)."""

    def dependency(user: UserProfile | None = Depends(get_optional_user)) -> UserProfile | None:
        if user is None:
            if not allow_anonymous:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required",
                )
            return None
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized for this action",
            )
        return user

    return dependency
