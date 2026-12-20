"""Lightweight, secure authentication (bcrypt + persistent Remember-Me sessions)."""

from __future__ import annotations

import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt

from src.database import MarketRepository

SESSION_DAYS = 14
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")


class AuthError(ValueError):
    """Raised on invalid registration, login, or session input."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def _future_iso(days: int) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(days=days))
        .replace(tzinfo=None)
        .isoformat(timespec="seconds")
    )


def validate_password_strength(password: str) -> list[str]:
    """Return unmet password rules (empty list means valid)."""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("At least 8 characters")
    if not re.search(r"[A-Za-z]", password):
        errors.append("At least 1 letter")
    if not re.search(r"\d", password):
        errors.append("At least 1 number")
    return errors


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _sanitize_user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def register_user(
    repo: MarketRepository,
    username: str,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> dict[str, Any]:
    """Register a new CryptoLens account with bcrypt password hashing."""
    username_clean = username.strip()
    full_name_clean = full_name.strip()
    email_clean = email.strip().lower()

    if not USERNAME_REGEX.match(username_clean):
        raise AuthError(
            "Username must be 3–30 characters (letters, numbers, _, ., - only)."
        )
    if len(full_name_clean) < 2:
        raise AuthError("Please enter your full name.")
    if not EMAIL_REGEX.match(email_clean):
        raise AuthError("Please enter a valid email address.")
    if password != confirm_password:
        raise AuthError("Password and Confirm Password do not match.")

    weak = validate_password_strength(password)
    if weak:
        raise AuthError("Password needs: " + ", ".join(weak) + ".")

    if repo.query_one("SELECT user_id FROM users WHERE email = {p}", (email_clean,)):
        raise AuthError("An account with this email already exists.")
    if repo.query_one(
        "SELECT user_id FROM users WHERE LOWER(username) = LOWER({p})",
        (username_clean,),
    ):
        raise AuthError("This username is already taken.")

    user_id = str(uuid.uuid4())
    created_at = _now_iso()
    repo.execute(
        """
        INSERT INTO users (user_id, username, full_name, email, password_hash, created_at)
        VALUES ({p}, {p}, {p}, {p}, {p}, {p})
        """,
        (
            user_id,
            username_clean,
            full_name_clean,
            email_clean,
            hash_password(password),
            created_at,
        ),
    )
    return {
        "user_id": user_id,
        "username": username_clean,
        "full_name": full_name_clean,
        "email": email_clean,
        "created_at": created_at,
    }


def authenticate_user(
    repo: MarketRepository, email_or_username: str, password: str
) -> dict[str, Any]:
    """Authenticate an existing user by email or username."""
    ident = email_or_username.strip()
    if not ident or not password:
        raise AuthError("Please enter both your email/username and password.")

    row = repo.query_one(
        """
        SELECT * FROM users
        WHERE email = {p} OR LOWER(username) = LOWER({p})
        """,
        (ident.lower(), ident),
    )
    if not row or not verify_password(password, row["password_hash"]):
        raise AuthError("Invalid email/username or password.")
    return _sanitize_user(row)


def create_remember_session(repo: MarketRepository, user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    repo.execute(
        """
        INSERT INTO user_sessions (session_token, user_id, expires_at, created_at)
        VALUES ({p}, {p}, {p}, {p})
        """,
        (token, user_id, _future_iso(days=SESSION_DAYS), _now_iso()),
    )
    return token


def resolve_remember_session(
    repo: MarketRepository, token: str
) -> dict[str, Any] | None:
    if not token:
        return None
    row = repo.query_one(
        "SELECT user_id, expires_at FROM user_sessions WHERE session_token = {p}",
        (token,),
    )
    if not row:
        return None
    exp = datetime.fromisoformat(str(row["expires_at"]))
    if datetime.now(timezone.utc).replace(tzinfo=None) > exp:
        revoke_remember_session(repo, token)
        return None
    user_row = repo.query_one(
        "SELECT * FROM users WHERE user_id = {p}", (row["user_id"],)
    )
    return _sanitize_user(user_row) if user_row else None


def revoke_remember_session(repo: MarketRepository, token: str | None) -> None:
    if not token:
        return
    repo.execute("DELETE FROM user_sessions WHERE session_token = {p}", (token,))
