# RULE: All hashing / validation lives HERE. No other file does bcrypt / SHA256 directly.
# RULE: Never log passwords, tokens, or secrets.

import re
import secrets
import hashlib
import hmac
from datetime import datetime, timedelta, timezone

import bcrypt
import streamlit as st

# --- Config ---
BCRYPT_COST = 12
SESSION_EXPIRY_HOURS = 24
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# ============ Passwords ============

def hash_password(plain_password: str) -> str:
    """bcrypt hash. Returns string to store in DB. Never store plain password."""
    if not plain_password:
        raise ValueError("Password cannot be empty")
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt(rounds=BCRYPT_COST))
    return hashed.decode("utf-8")

def check_password(plain_password: str, password_hash: str) -> bool:
    """Constant-time check. Returns False on any error, never raises to UI."""
    try:
        if not plain_password or not password_hash:
            return False
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False

def is_strong_password(password: str) -> tuple[bool, str]:
    """Basic rule for Warm-Up: length only. Keep it simple for judges."""
    if not password:
        return False, "Password is required."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    return True, ""

# ============ Sessions / Tokens ============

def generate_session_token() -> str:
    """Raw token - give this to user (in session_state / cookie). Never store raw in DB."""
    return secrets.token_urlsafe(32)

def hash_token(token: str) -> str:
    """SHA256 of token - this is what we store in DB sessions collection."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def tokens_match(raw_token: str, stored_hash: str) -> bool:
    """Compare safely, no timing leak."""
    if not raw_token or not stored_hash:
        return False
    return hmac.compare_digest(hash_token(raw_token), stored_hash)

def session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=SESSION_EXPIRY_HOURS)

def is_session_expired(expires_at) -> bool:
    if not expires_at:
        return True
    # Handle naive datetimes from MongoDB (assume UTC)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) >= expires_at

# ============ Validation ============

def is_valid_email(email: str) -> bool:
    if not email:
        return False
    return bool(EMAIL_REGEX.match(email.strip().lower()))

def clean_email(email: str) -> str:
    return (email or "").strip().lower()

def is_valid_name(name: str) -> bool:
    return 1 <= len((name or "").strip()) <= 50

def is_valid_list_name(name: str) -> bool:
    return 1 <= len((name or "").strip()) <= 100

def is_valid_item_text(text: str) -> bool:
    return 1 <= len((text or "").strip()) <= 500

# ============ Rate Limiting ============
# Uses MongoDB rate_limits collection. If DB fails, allow (fail open for UX, log it)
# EE calls this in auth_controller before signup/login.

def check_rate_limit(key: str, max_attempts: int, window_minutes: int) -> tuple[bool, str]:
    """
    key: e.g. f"login:{ip}" or f"signup:{ip}" or f"login:{email}"
    Returns (allowed, message). If allowed=False, UI shows message.
    """
    try:
        from config.db_config import get_db
        db = get_db()
        now = datetime.now(timezone.utc)
        window_start = now - timedelta(minutes=window_minutes)

        # Clean old attempts for this key
        db.rate_limits.delete_many({"key": key, "created_at": {"$lt": window_start}})

        count = db.rate_limits.count_documents({"key": key, "created_at": {"$gte": window_start}})

        if count >= max_attempts:
            return False, f"Too many attempts. Please try again in {window_minutes} minutes."

        # Record this attempt
        db.rate_limits.insert_one({"key": key, "created_at": now})
        return True, ""
    except Exception as e:
        # Never block login because rate-limit DB failed - log and allow
        print(f"[security] rate-limit check failed: {e}")
        return True, ""

def get_client_ip() -> str:
    """Best-effort IP for rate-limiting. Streamlit Cloud hides real IP, so fallback is stable."""
    try:
        # Streamlit exposes headers via context in newer versions - try, else fallback
        from streamlit.web.server.websocket_headers import _get_websocket_headers
        headers = _get_websocket_headers()
        if headers:
            forwarded = headers.get("X-Forwarded-For", "")
            if forwarded:
                return forwarded.split(",")[0].strip()
            return headers.get("X-Real-Ip", "unknown")
    except Exception:
        pass
    # Fallback: use session_id as key - still limits per browser tab/session
    try:
        return st.session_state.get("_session_id", "unknown-session")
    except Exception:
        return "unknown-session"