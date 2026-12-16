"""Authentication, bcrypt password hashing, TOTP 2FA, sessions, and RBAC for CryptoLens."""

from __future__ import annotations

import io
import re
import secrets
import smtplib
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode

import bcrypt
import pyotp
import qrcode
import requests

from src.database import MarketRepository, resolve_secret

SESSION_DAYS = 14
CODE_EXPIRY_MINUTES = 30
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")


class AuthError(ValueError):
    """Raised when registration, authentication, or verification fails."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def _future_iso(minutes: int = 0, days: int = 0) -> str:
    dt = datetime.now(timezone.utc) + timedelta(minutes=minutes, days=days)
    return dt.replace(tzinfo=None).isoformat(timespec="seconds")


def validate_password_strength(password: str) -> list[str]:
    """Return a list of unmet password requirements (empty list means valid)."""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("At least 8 characters")
    if not re.search(r"[A-Z]", password):
        errors.append("At least 1 uppercase letter")
    if not re.search(r"[a-z]", password):
        errors.append("At least 1 lowercase letter")
    if not re.search(r"\d", password):
        errors.append("At least 1 number")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("At least 1 special character (e.g. !@#$%)")
    return errors


def hash_password(password: str) -> str:
    """Hash password securely using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    """Verify plaintext password against stored bcrypt hash."""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def smtp_is_configured() -> bool:
    return bool(
        resolve_secret("SMTP_HOST")
        and resolve_secret("SMTP_USER")
        and resolve_secret("SMTP_PASS")
    )


def send_email_if_configured(to_email: str, subject: str, body: str) -> bool:
    """Send transactional email via SMTP when configured; returns True if sent."""
    host = resolve_secret("SMTP_HOST")
    user = resolve_secret("SMTP_USER")
    password = resolve_secret("SMTP_PASS")
    if not (host and user and password):
        return False
    port = int(resolve_secret("SMTP_PORT", "587") or "587")
    sender = resolve_secret("SMTP_FROM", user) or user

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(body)

    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
    return True


def _is_bootstrap_admin(email: str) -> bool:
    raw = resolve_secret("ADMIN_EMAILS", "") or ""
    allowed = {e.strip().lower() for e in raw.split(",") if e.strip()}
    return email.lower() in allowed


def register_user(
    repo: MarketRepository,
    username: str,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> dict[str, Any]:
    """Register a new user with bcrypt hash, default portfolio, and verification code."""
    repo.init_schema()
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
        raise AuthError("Password requirements not met: " + ", ".join(weak) + ".")

    existing_email = repo.query_one(
        "SELECT user_id FROM users WHERE email = {p}", (email_clean,)
    )
    if existing_email:
        raise AuthError("An account with this email already exists.")

    existing_user = repo.query_one(
        "SELECT user_id FROM users WHERE LOWER(username) = LOWER({p})",
        (username_clean,),
    )
    if existing_user:
        raise AuthError("This username is already taken.")

    user_id = str(uuid.uuid4())
    code = f"{secrets.randbelow(900000) + 100000}"
    expires = _future_iso(minutes=CODE_EXPIRY_MINUTES)
    created_at = _now_iso()
    role = "admin" if _is_bootstrap_admin(email_clean) else "user"

    repo.execute(
        """
        INSERT INTO users (
            user_id, username, full_name, email, password_hash, role,
            is_verified, auth_provider, verification_code, verification_expires_at, created_at
        ) VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
        """,
        (
            user_id,
            username_clean,
            full_name_clean,
            email_clean,
            hash_password(password),
            role,
            0,
            "local",
            code,
            expires,
            created_at,
        ),
    )

    # Create a starter portfolio for the user
    repo.execute(
        """
        INSERT INTO portfolios (portfolio_id, user_id, name, description, created_at)
        VALUES ({p}, {p}, {p}, {p}, {p})
        """,
        (
            str(uuid.uuid4()),
            user_id,
            "Main Portfolio",
            "Default cryptocurrency holdings portfolio",
            created_at,
        ),
    )

    emailed = False
    try:
        emailed = send_email_if_configured(
            email_clean,
            "CryptoLens Email Verification Code",
            f"Hi {full_name_clean},\n\nYour CryptoLens verification code is: {code}\n"
            f"It expires in {CODE_EXPIRY_MINUTES} minutes.",
        )
    except Exception:
        emailed = False

    user = get_user_by_id(repo, user_id)
    return {
        "user": user,
        "emailed": emailed,
        "dev_verification_code": None if emailed else code,
    }


def verify_user_email(repo: MarketRepository, email: str, code: str) -> bool:
    email_clean = email.strip().lower()
    row = repo.query_one(
        """
        SELECT user_id, verification_code, verification_expires_at, is_verified
        FROM users WHERE email = {p}
        """,
        (email_clean,),
    )
    if not row:
        raise AuthError("No account found for that email.")
    if int(row["is_verified"]) == 1:
        return True
    if not row["verification_code"] or row["verification_code"] != code.strip():
        raise AuthError("Invalid verification code.")
    if row["verification_expires_at"]:
        exp = datetime.fromisoformat(str(row["verification_expires_at"]))
        if datetime.now(timezone.utc).replace(tzinfo=None) > exp:
            raise AuthError("Verification code expired. Please request a new code.")

    repo.execute(
        """
        UPDATE users
        SET is_verified = 1, verification_code = NULL, verification_expires_at = NULL
        WHERE user_id = {p}
        """,
        (row["user_id"],),
    )
    return True


def resend_verification_code(repo: MarketRepository, email: str) -> dict[str, Any]:
    email_clean = email.strip().lower()
    row = repo.query_one(
        "SELECT user_id, full_name, is_verified FROM users WHERE email = {p}",
        (email_clean,),
    )
    if not row:
        raise AuthError("No account found for that email.")
    if int(row["is_verified"]) == 1:
        raise AuthError("This email is already verified.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = _future_iso(minutes=CODE_EXPIRY_MINUTES)
    repo.execute(
        """
        UPDATE users
        SET verification_code = {p}, verification_expires_at = {p}
        WHERE user_id = {p}
        """,
        (code, expires, row["user_id"]),
    )
    emailed = False
    try:
        emailed = send_email_if_configured(
            email_clean,
            "CryptoLens Email Verification Code",
            f"Hi {row['full_name']},\n\nYour new verification code is: {code}",
        )
    except Exception:
        emailed = False

    return {"emailed": emailed, "dev_verification_code": None if emailed else code}


def authenticate_user(
    repo: MarketRepository, email_or_username: str, password: str
) -> dict[str, Any]:
    """Validate login credentials; returns user or 2FA challenge."""
    repo.init_schema()
    ident = email_or_username.strip()
    row = repo.query_one(
        """
        SELECT * FROM users
        WHERE email = {p} OR LOWER(username) = LOWER({p})
        """,
        (ident.lower(), ident),
    )
    if not row:
        raise AuthError("Invalid email/username or password.")
    if row["auth_provider"] == "google" and not row["password_hash"]:
        raise AuthError("This account uses Google Sign-In. Please continue with Google.")
    if not verify_password(password, row["password_hash"]):
        raise AuthError("Invalid email/username or password.")

    return {
        "requires_2fa": bool(int(row["two_factor_enabled"] or 0)),
        "user": _sanitize_user(row),
        "totp_secret": row["totp_secret"],
    }


def initiate_password_reset(repo: MarketRepository, email: str) -> dict[str, Any]:
    email_clean = email.strip().lower()
    row = repo.query_one(
        "SELECT user_id, full_name FROM users WHERE email = {p}",
        (email_clean,),
    )
    if not row:
        raise AuthError("No account found with that email address.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = _future_iso(minutes=CODE_EXPIRY_MINUTES)
    repo.execute(
        "UPDATE users SET reset_code = {p}, reset_expires_at = {p} WHERE user_id = {p}",
        (code, expires, row["user_id"]),
    )

    emailed = False
    try:
        emailed = send_email_if_configured(
            email_clean,
            "CryptoLens Password Reset Code",
            f"Hi {row['full_name']},\n\nYour password reset code is: {code}\n"
            f"Expires in {CODE_EXPIRY_MINUTES} minutes.",
        )
    except Exception:
        emailed = False

    return {"emailed": emailed, "dev_reset_code": None if emailed else code}


def complete_password_reset(
    repo: MarketRepository,
    email: str,
    code: str,
    new_password: str,
    confirm_password: str,
) -> bool:
    email_clean = email.strip().lower()
    if new_password != confirm_password:
        raise AuthError("New password and confirmation do not match.")
    weak = validate_password_strength(new_password)
    if weak:
        raise AuthError("Password requirements not met: " + ", ".join(weak) + ".")

    row = repo.query_one(
        "SELECT user_id, reset_code, reset_expires_at FROM users WHERE email = {p}",
        (email_clean,),
    )
    if not row or not row["reset_code"] or row["reset_code"] != code.strip():
        raise AuthError("Invalid password reset code.")
    if row["reset_expires_at"]:
        exp = datetime.fromisoformat(str(row["reset_expires_at"]))
        if datetime.now(timezone.utc).replace(tzinfo=None) > exp:
            raise AuthError("Reset code expired. Request a new code.")

    repo.execute(
        """
        UPDATE users
        SET password_hash = {p}, reset_code = NULL, reset_expires_at = NULL
        WHERE user_id = {p}
        """,
        (hash_password(new_password), row["user_id"]),
    )
    return True


def setup_totp_secret(repo: MarketRepository, user_id: str, email: str) -> dict[str, str]:
    """Generate a new TOTP secret & provisioning URI for authenticator apps."""
    secret = pyotp.random_base32()
    repo.execute(
        "UPDATE users SET totp_secret = {p} WHERE user_id = {p}",
        (secret, user_id),
    )
    uri = pyotp.totp.TOTP(secret).provisioning_uri(name=email, issuer_name="CryptoLens")
    return {"secret": secret, "uri": uri}


def generate_totp_qr_bytes(provisioning_uri: str) -> bytes:
    img = qrcode.make(provisioning_uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def verify_totp_code(secret: str | None, code: str) -> bool:
    if not secret:
        return False
    cleaned = re.sub(r"\s+", "", code or "")
    if not cleaned.isdigit():
        return False
    return bool(pyotp.TOTP(secret).verify(cleaned, valid_window=1))


def enable_totp(repo: MarketRepository, user_id: str, code: str) -> bool:
    row = repo.query_one(
        "SELECT totp_secret FROM users WHERE user_id = {p}", (user_id,)
    )
    if not row or not verify_totp_code(row["totp_secret"], code):
        raise AuthError("Invalid 6-digit authenticator code.")
    repo.execute(
        "UPDATE users SET two_factor_enabled = 1 WHERE user_id = {p}", (user_id,)
    )
    return True


def disable_totp(repo: MarketRepository, user_id: str) -> None:
    repo.execute(
        "UPDATE users SET two_factor_enabled = 0, totp_secret = NULL WHERE user_id = {p}",
        (user_id,),
    )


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


def resolve_remember_session(repo: MarketRepository, token: str) -> dict[str, Any] | None:
    if not token:
        return None
    repo.init_schema()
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
    return get_user_by_id(repo, row["user_id"])


def revoke_remember_session(repo: MarketRepository, token: str | None) -> None:
    if not token:
        return
    repo.execute("DELETE FROM user_sessions WHERE session_token = {p}", (token,))


def get_user_by_id(repo: MarketRepository, user_id: str) -> dict[str, Any] | None:
    row = repo.query_one("SELECT * FROM users WHERE user_id = {p}", (user_id,))
    return _sanitize_user(row) if row else None


def _sanitize_user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "is_verified": bool(int(row["is_verified"] or 0)),
        "auth_provider": row["auth_provider"],
        "two_factor_enabled": bool(int(row["two_factor_enabled"] or 0)),
        "created_at": row["created_at"],
    }


# --- Optional Google OAuth2 Integration ---

def google_oauth_configured() -> bool:
    return bool(
        resolve_secret("GOOGLE_CLIENT_ID")
        and resolve_secret("GOOGLE_CLIENT_SECRET")
        and resolve_secret("GOOGLE_REDIRECT_URI")
    )


def build_google_auth_url(state_token: str) -> str:
    params = {
        "client_id": resolve_secret("GOOGLE_CLIENT_ID"),
        "redirect_uri": resolve_secret("GOOGLE_REDIRECT_URI"),
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "state": state_token,
        "prompt": "select_account",
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


def login_with_google_code(repo: MarketRepository, code: str) -> dict[str, Any]:
    """Exchange Google OAuth authorization code and sign in / auto-register user."""
    if not google_oauth_configured():
        raise AuthError("Google OAuth is not configured on this server.")

    token_resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": resolve_secret("GOOGLE_CLIENT_ID"),
            "client_secret": resolve_secret("GOOGLE_CLIENT_SECRET"),
            "redirect_uri": resolve_secret("GOOGLE_REDIRECT_URI"),
            "grant_type": "authorization_code",
        },
        timeout=10,
    )
    if token_resp.status_code != 200:
        raise AuthError("Google sign-in token exchange failed.")
    access_token = token_resp.json().get("access_token")
    if not access_token:
        raise AuthError("Google did not return an access token.")

    info_resp = requests.get(
        "https://www.googleapis.com/oauth2/v2/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=10,
    )
    if info_resp.status_code != 200:
        raise AuthError("Failed to fetch Google user profile.")
    profile = info_resp.json()
    email_clean = str(profile.get("email", "")).strip().lower()
    full_name = str(profile.get("name", email_clean.split("@")[0])).strip()
    if not email_clean:
        raise AuthError("Google account did not share an email address.")

    existing = repo.query_one("SELECT * FROM users WHERE email = {p}", (email_clean,))
    if existing:
        if int(existing["is_verified"] or 0) == 0:
            repo.execute(
                "UPDATE users SET is_verified = 1 WHERE user_id = {p}",
                (existing["user_id"],),
            )
            existing["is_verified"] = 1
        return _sanitize_user(existing)

    user_id = str(uuid.uuid4())
    base_username = re.sub(r"[^a-zA-Z0-9_.-]", "", email_clean.split("@")[0])[:20] or "user"
    username = f"{base_username}_{secrets.token_hex(2)}"
    role = "admin" if _is_bootstrap_admin(email_clean) else "user"
    now = _now_iso()

    repo.execute(
        """
        INSERT INTO users (
            user_id, username, full_name, email, password_hash, role,
            is_verified, auth_provider, created_at
        ) VALUES ({p}, {p}, {p}, {p}, NULL, {p}, 1, 'google', {p})
        """,
        (user_id, username, full_name, email_clean, role, now),
    )
    repo.execute(
        """
        INSERT INTO portfolios (portfolio_id, user_id, name, description, created_at)
        VALUES ({p}, {p}, {p}, {p}, {p})
        """,
        (
            str(uuid.uuid4()),
            user_id,
            "Main Portfolio",
            "Default cryptocurrency holdings portfolio",
            now,
        ),
    )
    return get_user_by_id(repo, user_id)  # type: ignore[return-value]


# --- Admin Helpers ---

def list_all_users(repo: MarketRepository) -> list[dict[str, Any]]:
    rows = repo.query_all(
        """
        SELECT user_id, username, full_name, email, role, is_verified,
               auth_provider, two_factor_enabled, created_at
        FROM users
        ORDER BY created_at DESC
        """
    )
    return [_sanitize_user(r) for r in rows]


def update_user_role(repo: MarketRepository, target_user_id: str, new_role: str) -> None:
    if new_role not in {"user", "admin"}:
        raise AuthError("Role must be 'user' or 'admin'.")
    repo.execute(
        "UPDATE users SET role = {p} WHERE user_id = {p}",
        (new_role, target_user_id),
    )


def set_user_verified(repo: MarketRepository, target_user_id: str, verified: bool) -> None:
    repo.execute(
        "UPDATE users SET is_verified = {p} WHERE user_id = {p}",
        (1 if verified else 0, target_user_id),
    )


def get_system_stats(repo: MarketRepository) -> dict[str, int]:
    users = repo.query_one("SELECT COUNT(*) AS c FROM users") or {"c": 0}
    portfolios = repo.query_one("SELECT COUNT(*) AS c FROM portfolios") or {"c": 0}
    holdings = repo.query_one("SELECT COUNT(*) AS c FROM portfolio_holdings") or {"c": 0}
    alerts = repo.query_one("SELECT COUNT(*) AS c FROM price_alerts") or {"c": 0}
    candles = repo.query_one("SELECT COUNT(*) AS c FROM daily_market_data") or {"c": 0}
    return {
        "users": int(users["c"]),
        "portfolios": int(portfolios["c"]),
        "holdings": int(holdings["c"]),
        "alerts": int(alerts["c"]),
        "coinbase_candles": int(candles["c"]),
    }
