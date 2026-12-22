"""Sign-up, login, logout and session checks.

How app.py uses this, at the top of every run:

    user = validate_session()
    if user is None:
        show the login page, then st.stop()

After signup(), login() or logout() succeeds, call st.rerun().

Always take the user id from the user returned here, never from st.session_state or
the URL, because the visitor could have changed those.
"""
import json
import secrets
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address

import streamlit as st
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from config.db_config import get_collections
from models import session_model, user_model
from services import audit, security

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72  # bcrypt cannot use anything past 72 bytes

LOGIN_LIMIT = (5, timedelta(minutes=15))
SIGNUP_LIMIT = (3, timedelta(hours=1))

ERROR_EMPTY = "All fields required"
ERROR_DUPLICATE = "Account already exists"
ERROR_EMAIL = "Please enter a valid email address"
ERROR_CREDENTIALS = "Invalid email or password"
ERROR_PASSWORD_LENGTH = "Password must be between 8 and 72 characters"
ERROR_TOO_MANY = "Too many attempts. Please try again later"

COOKIE_NAME = "todo_session"
_TOKEN_KEY = "session_token"
_CLEAR_COOKIE_KEY = "clear_session_cookie"
_IGNORE_COOKIE_KEY = "ignore_session_cookie"


def signup(email, name, password):
    """Create an account and log in. Returns an error message, or None on success."""
    email, name = security.clean_email(email), (name or "").strip()
    if not email or not name or not password:
        return ERROR_EMPTY
    if not security.is_valid_email(email):
        return ERROR_EMAIL
    if (len(password) < MIN_PASSWORD_LENGTH
            or len(password.encode()) > MAX_PASSWORD_BYTES):
        return ERROR_PASSWORD_LENGTH
    if not _allow_attempt("signup", *SIGNUP_LIMIT):
        audit.log_rate_limit_blocked(None, "signup")
        return ERROR_TOO_MANY

    try:
        user_id = user_model.create_user(email, name, security.hash_password(password))
    except DuplicateKeyError:
        return ERROR_DUPLICATE

    audit.log_signup(user_id)
    _start_session(user_id)
    return None


def login(email, password):
    """Log in. Returns an error message, or None on success."""
    email = security.clean_email(email)
    if not email or not password:
        return ERROR_EMPTY
    if not _allow_attempt("login", *LOGIN_LIMIT):
        audit.log_rate_limit_blocked(None, "login")
        return ERROR_TOO_MANY

    if not _password_matches(password, user_model.get_password_hash(email)):
        audit.log_login_failed(email)
        return ERROR_CREDENTIALS

    user_id = user_model.get_user_by_email(email)["_id"]
    audit.log_login(user_id)
    _start_session(user_id)
    return None


def logout():
    """Revoke the session, so its token can never be used again."""
    user = current_user()
    if user:
        session_model.revoke_session(security.hash_token(_current_token()))
        audit.log_logout(user["_id"])
    _forget_token()


def validate_session(token=None):
    """Return the logged-in user, or None, and keep the browser cookie up to date.

    For app.py, once per run. Other controllers use current_user(). Without a
    token, it uses the one in st.session_state or the browser cookie.
    """
    user = current_user(token)
    _sync_cookie()
    return user


def current_user(token=None):
    """Return the logged-in user (never their password hash), or None.

    The token is checked against the database every time, so editing
    st.session_state or the cookie gives no access.
    """
    token = token or _current_token()
    session = token and session_model.get_session(security.hash_token(token))
    user = session and user_model.get_user_by_id(session["user_id"])
    if user:
        st.session_state[_TOKEN_KEY] = token
    elif token:
        _forget_token()
    return user or None


# --- Passwords ----------------------------------------------------------------

# Checked when the account does not exist, so that an unknown email takes as
# long to reject as a wrong password.
_DUMMY_HASH = security.hash_password(secrets.token_urlsafe(16))


def _password_matches(password, password_hash):
    matches = security.check_password(password, password_hash or _DUMMY_HASH)
    return matches and password_hash is not None


# --- Session token and cookie -------------------------------------------------

def _start_session(user_id):
    token = security.generate_session_token()
    session_model.create_session(user_id, security.hash_token(token))
    st.session_state[_TOKEN_KEY] = token
    st.session_state.pop(_CLEAR_COOKIE_KEY, None)


def _current_token():
    token = st.session_state.get(_TOKEN_KEY)
    if not token and not st.session_state.get(_IGNORE_COOKIE_KEY):
        token = st.context.cookies.get(COOKIE_NAME)  # a new tab or a refreshed page
    return token if isinstance(token, str) else None


def _forget_token():
    st.session_state[_TOKEN_KEY] = None
    # Streamlit keeps showing the old cookie until the page is refreshed.
    st.session_state[_IGNORE_COOKIE_KEY] = True
    st.session_state[_CLEAR_COOKIE_KEY] = True


def _sync_cookie():
    """Copy the token to a browser cookie, because a refresh clears session_state."""
    token = st.session_state.get(_TOKEN_KEY)
    if token:
        if st.context.cookies.get(COOKIE_NAME) == token:
            return
        max_age = int(session_model.SESSION_LIFETIME.total_seconds())
    elif st.session_state.pop(_CLEAR_COOKIE_KEY, False):
        token, max_age = "", 0
    else:
        return
    cookie = f"{COOKIE_NAME}={token}; Max-Age={max_age}; Path=/; SameSite=Lax"
    st.html(
        "<script>document.cookie = "
        f"{json.dumps(cookie)} + (location.protocol === 'https:' ? '; Secure' : '');"
        "</script>",
        unsafe_allow_javascript=True,
    )


# --- Rate limits --------------------------------------------------------------

def _is_public(address):
    try:
        return ip_address(address).is_global
    except ValueError:
        return False


def _client_ip():
    """Return the visitor's IP address.

    On a hosting platform the direct connection comes from its proxy, so every
    visitor would share one address and one limit. In that case use the last
    public address in X-Forwarded-For: the proxy adds that one itself, while
    earlier ones can be faked by the visitor.
    """
    direct = st.context.ip_address  # None on localhost
    if direct and _is_public(direct):
        return direct
    forwarded = ",".join(st.context.headers.get_all("X-Forwarded-For")).split(",")
    for address in reversed(forwarded):
        if _is_public(address.strip()):
            return address.strip()
    return direct or "localhost"


def _allow_attempt(action, limit, window):
    """Count an attempt; return False once this IP has used up its limit.

    The attempt is counted before the work is done, so sending many requests at
    once does not get around the limit.
    """
    limits = get_collections()["rate_limits"]
    key = f"{action}:{_client_ip()}"
    now = datetime.now(timezone.utc)
    limits.delete_many({"expires_at": {"$lte": now}})

    def count():
        return limits.find_one_and_update(
            {"_id": key},
            {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": now + window}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )["count"]

    try:
        return count() <= limit
    except DuplicateKeyError:  # another request created the record first
        return count() <= limit
