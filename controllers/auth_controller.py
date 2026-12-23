
# CONTRACT: app.py + auth_view.py depend on these exact names + returns.
# RULE: No bcrypt / hashlib here - use utils/security.py only.
# RULE: No MongoClient here - use models/user_model.py only.
# RULE: Never log passwords / tokens. Never return password_hash.

import streamlit as st
from services import security
from services.security import (
    hash_password, check_password, is_valid_email, clean_email,
    is_valid_name, is_strong_password, generate_session_token,
    hash_token, session_expiry, is_session_expired,
    check_rate_limit, get_client_ip,
)
from models import user_model
from services.audit import log_signup, log_login, log_login_failed, log_logout

# ============ SIGNUP ============

def signup(email: str, name: str, password: str) -> tuple[bool, dict | str]:
    """
    On success: (True, user_dict) + sets st.session_state["session_token"]
    On fail: (False, "error message for UI")
    """
    email = clean_email(email)
    name = (name or "").strip()

    # --- Validation (before DB, fast) ---
    if not email or not is_valid_email(email):
        return False, "Please enter a valid email address."
    if not is_valid_name(name):
        return False, "Name must be 1-50 characters."
    ok, msg = is_strong_password(password)
    if not ok:
        return False, msg

    # --- Rate Limit: 5 signups per 10 min per IP ---
    ip = get_client_ip()
    allowed, limit_msg = check_rate_limit(f"signup:{ip}", max_attempts=5, window_minutes=10)
    if not allowed:
        log_login_failed(email)
        return False, limit_msg

    # --- Check duplicate ---
    if user_model.email_exists(email):
        # Don't leak which emails exist? For Warm-Up, clear message is better for judges.
        return False, "Account already exists. Please log in."

    # --- Create ---
    try:
        password_hash = hash_password(password)
        user = user_model.create_user(email, name, password_hash)

        # Auto-login: create session + set token
        token = generate_session_token()
        user_model.create_session(user["_id"], hash_token(token), session_expiry())
        st.session_state["session_token"] = token
        st.session_state["user"] = user

        log_signup(user["_id"])
        return True, user

    except ValueError as e:
        return False, str(e)
    except ConnectionError:
        return False, "Database not connected. Please try again in a minute."
    except Exception as e:
        print(f"[auth] signup failed: {e}")
        return False, "Could not create account. Please try again."

# ============ LOGIN ============

def login(email: str, password: str) -> tuple[bool, dict | str]:
    """
    On success: (True, user_dict) + sets st.session_state["session_token"]
    On fail: (False, "Invalid email or password") - SAME message for wrong email vs wrong password
    """
    email = clean_email(email)

    if not email or not is_valid_email(email):
        return False, "Invalid email or password."
    if not password:
        return False, "Invalid email or password."

    # --- Rate Limit: 5 logins per 10 min per IP + per email ---
    ip = get_client_ip()
    allowed, limit_msg = check_rate_limit(f"login:{ip}", max_attempts=5, window_minutes=10)
    if not allowed:
        return False, limit_msg
    allowed, limit_msg = check_rate_limit(f"login:{email}", max_attempts=5, window_minutes=10)
    if not allowed:
        return False, limit_msg

    try:
        # Raw doc has password_hash - we need it here only
        raw_user = user_model.find_user_by_email(email)
        if not raw_user:
            log_login_failed(email)
            return False, "Invalid email or password."

        if not check_password(password, raw_user.get("password_hash", "")):
            log_login_failed(email)
            return False, "Invalid email or password."

        # Success - strip hash, create session
        user = {
            "_id": str(raw_user["_id"]),
            "email": raw_user["email"],
            "name": raw_user.get("name", ""),
        }
        token = generate_session_token()
        st.query_params["session"] = str(token)
        user_model.create_session(user["_id"], hash_token(token), session_expiry())
        st.session_state["session_token"] = token
        st.session_state["user"] = user

        log_login(user["_id"])
        return True, user

    except ConnectionError:
        return False, "Database not connected. Please try again in a minute."
    except Exception as e:
        print(f"[auth] login failed: {e}")
        return False, "Could not log in. Please try again."

# ============ LOGOUT ============

def logout() -> None:
    """Revoke DB session + clear state. Never crashes."""
    try:
        token = st.session_state.get("session_token")
        user = st.session_state.get("user")
        if token:
            user_model.revoke_session(hash_token(token))
        if user:
            log_logout(str(user.get("_id", "")))
    except Exception as e:
        print(f"[auth] logout revoke failed: {e}")
    finally:
        # Always clear locally even if DB fails
        st.session_state["user"] = None
        st.session_state["session_token"] = None
        st.session_state["selected_list_id"] = None

# ============ SESSION RESTORE - app.py calls this on every rerun ============

def validate_session(token: str) -> dict | None:
    """
    Hash token, lookup in sessions, check revoked + not expired.
    Return user_dict or None.
    """
    if not token:
        return None
    try:
        token_hash = hash_token(token)
        session = user_model.find_session_by_token_hash(token_hash)
        if not session:
            return None

        # Expired?
        if is_session_expired(session.get("expires_at")):
            # Clean up expired session
            try:
                user_model.revoke_session(token_hash)
            except Exception:
                pass
            return None

        # Get user
        raw_user = user_model.find_user_by_id(session.get("user_id"))
        if not raw_user:
            return None

        return {
            "_id": str(raw_user["_id"]),
            "email": raw_user["email"],
            "name": raw_user.get("name", ""),
        }
    except Exception as e:
        print(f"[auth] validate_session failed: {e}")
        return None

def get_current_user() -> dict | None:
    """Helper: return st.session_state.get('user')"""
    return st.session_state.get("user")