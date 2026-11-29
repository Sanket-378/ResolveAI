"""Authentication, password storage, JWT cookies, and demo-account lifecycle."""

from __future__ import annotations

import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from fastapi import HTTPException, Request, Response, status
from pwdlib import PasswordHash

from app.core.config import Settings, get_settings
from app.services.database import connect, initialize_database


PASSWORD_HASHER = PasswordHash.recommended()


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    full_name: str
    email: str
    role: str
    account_status: str
    account_type: str
    expires_at: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == "ADMIN"

    @property
    def is_demo(self) -> bool:
        return self.account_type == "DEMO"

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "account_type": self.account_type,
        }


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password, password_hash)
    except Exception:
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat()


def _user_from_row(row: sqlite3.Row | None) -> AuthenticatedUser | None:
    if row is None:
        return None
    return AuthenticatedUser(
        id=int(row["id"]), full_name=row["full_name"], email=row["email"], role=row["role"],
        account_status=row["account_status"], account_type=row["account_type"], expires_at=row["expires_at"],
    )


def _user_row_by_id(connection: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def get_user_by_id(user_id: int, settings: Settings | None = None) -> AuthenticatedUser | None:
    connection = connect(settings)
    try:
        return _user_from_row(_user_row_by_id(connection, user_id))
    finally:
        connection.close()


def get_user_by_email(email: str, settings: Settings | None = None) -> tuple[AuthenticatedUser | None, str | None]:
    connection = connect(settings)
    try:
        row = connection.execute("SELECT * FROM users WHERE email = ?", (normalize_email(email),)).fetchone()
        return _user_from_row(row), row["password_hash"] if row else None
    finally:
        connection.close()


def list_users(settings: Settings | None = None) -> list[dict[str, Any]]:
    connection = connect(settings)
    try:
        rows = connection.execute("SELECT id, full_name, email, role, account_status, account_type, created_at, updated_at, expires_at FROM users ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def create_user(
    full_name: str,
    email: str,
    password: str,
    *,
    role: str = "EMPLOYEE",
    account_type: str = "REGISTERED",
    expires_at: str | None = None,
    settings: Settings | None = None,
) -> AuthenticatedUser:
    selected = settings or get_settings()
    initialize_database(selected)
    name = " ".join(full_name.strip().split())
    normalized_email = normalize_email(email)
    if len(name) < 2:
        raise ValueError("Full name must contain at least two characters.")
    if role not in {"EMPLOYEE", "ADMIN"} or account_type not in {"REGISTERED", "DEMO"}:
        raise ValueError("Invalid account type.")
    now = _iso(_now())
    connection = connect(selected)
    try:
        cursor = connection.execute(
            "INSERT INTO users (full_name, email, password_hash, role, account_status, account_type, created_at, updated_at, expires_at) VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?)",
            (name, normalized_email, hash_password(password), role, account_type, now, now, expires_at),
        )
        row = _user_row_by_id(connection, cursor.lastrowid)
        return _user_from_row(row)  # type: ignore[return-value]
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with that email already exists.") from exc
    finally:
        connection.close()


def cleanup_expired_demo_data(settings: Settings | None = None) -> int:
    selected = settings or get_settings()
    now = _iso(_now())
    connection = connect(selected)
    try:
        connection.execute("BEGIN IMMEDIATE")
        ids = [row[0] for row in connection.execute("SELECT id FROM users WHERE account_type = 'DEMO' AND expires_at IS NOT NULL AND expires_at <= ?", (now,)).fetchall()]
        if ids:
            placeholders = ",".join("?" for _ in ids)
            connection.execute(f"DELETE FROM ticket_history WHERE ticket_row_id IN (SELECT id FROM tickets WHERE owner_user_id IN ({placeholders}))", ids)
            connection.execute(f"DELETE FROM tickets WHERE owner_user_id IN ({placeholders})", ids)
            connection.execute(f"DELETE FROM users WHERE id IN ({placeholders})", ids)
        connection.commit()
        return len(ids)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_demo_user(settings: Settings | None = None) -> tuple[AuthenticatedUser, str]:
    selected = settings or get_settings()
    cleanup_expired_demo_data(selected)
    now = _now()
    password = secrets.token_urlsafe(32)
    email = f"demo-{uuid4().hex}@demo.resolveai.local"
    user = create_user("ResolveAI Demo Visitor", email, password, account_type="DEMO", expires_at=_iso(now + timedelta(minutes=selected.demo_session_expire_minutes)), settings=selected)
    return user, password


def _token_for(user: AuthenticatedUser, settings: Settings) -> str:
    now = _now()
    expires = now + timedelta(minutes=settings.demo_session_expire_minutes if user.is_demo else settings.jwt_access_token_expire_minutes)
    return jwt.encode({"sub": str(user.id), "role": user.role, "account_type": user.account_type, "iat": int(now.timestamp()), "exp": int(expires.timestamp()), "jti": uuid4().hex}, settings.jwt_secret_key, algorithm="HS256")


def access_token_for(user: AuthenticatedUser, settings: Settings | None = None) -> str:
    """Issue the same short-lived JWT used by the HttpOnly cookie transport.

    The frontend keeps this optional deployment fallback in memory only for
    cross-site hosts where browsers block third-party cookies.
    """
    return _token_for(user, settings or get_settings())


def set_auth_cookies(response: Response, user: AuthenticatedUser, settings: Settings | None = None) -> str:
    selected = settings or get_settings()
    csrf = secrets.token_urlsafe(32)
    common = {"secure": selected.cookie_secure, "samesite": selected.cookie_samesite, "path": "/"}
    max_age = (selected.demo_session_expire_minutes if user.is_demo else selected.jwt_access_token_expire_minutes) * 60
    response.set_cookie(selected.access_cookie_name, access_token_for(user, selected), httponly=True, max_age=max_age, **common)
    response.set_cookie(selected.csrf_cookie_name, csrf, httponly=False, max_age=max_age, **common)
    return csrf


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    selected = settings or get_settings()
    response.delete_cookie(selected.access_cookie_name, path="/")
    response.delete_cookie(selected.csrf_cookie_name, path="/")


def _decode_user(request: Request, settings: Settings) -> AuthenticatedUser:
    token = request.cookies.get(settings.access_cookie_name)
    authorization = request.headers.get("Authorization", "")
    if not token and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required.")
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="The authentication session is invalid or expired.") from exc
    user = get_user_by_id(user_id, settings)
    if not user or user.account_status != "ACTIVE" or (user.expires_at and user.expires_at <= _iso(_now())):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="The authentication session is invalid or expired.")
    return user


def current_user(request: Request) -> AuthenticatedUser:
    return _decode_user(request, get_settings())


def require_csrf(request: Request) -> None:
    settings = get_settings()
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get("X-CSRF-Token")
    access_cookie = request.cookies.get(settings.access_cookie_name)
    if not access_cookie and request.headers.get("Authorization", "").lower().startswith("bearer "):
        if not header_token:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed.")
        return
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed.")


def csrf_token(request: Request, settings: Settings | None = None) -> str | None:
    return request.cookies.get((settings or get_settings()).csrf_cookie_name)
