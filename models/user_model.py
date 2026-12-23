# models/user_model.py
# OWNER: EE Postgrad
# RULE: Only file that touches users + sessions collections.
# RULE: Never return password_hash to controllers/views.

from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId
from config.db_config import get_db
from services.security import hash_token

def _users():
    db = get_db()
    if db is None:
        raise ConnectionError("Database not connected.")
    return db["users"]

def _sessions():
    db = get_db()
    if db is None:
        raise ConnectionError("Database not connected.")
    return db["sessions"]

def _now():
    return datetime.now(timezone.utc)

def _to_object_id(id_str):
    if isinstance(id_str, ObjectId):
        return id_str
    try:
        return ObjectId(str(id_str))
    except (InvalidId, TypeError, ValueError):
        return None

def _serialise_user(doc):
    """Strip password_hash, convert _id to string."""
    if not doc:
        return None
    out = dict(doc)
    out["_id"] = str(out["_id"])
    out.pop("password_hash", None)
    out.pop("password", None)
    return out

# ============ USERS ============

def find_user_by_email(email: str):
    """Return raw doc WITH password_hash - for login check only. Never to UI."""
    if not email:
        return None
    return _users().find_one({"email": email.strip().lower()})

def find_user_by_id(user_id: str):
    oid = _to_object_id(user_id)
    if not oid:
        return None
    return _users().find_one({"_id": oid})

def create_user(email: str, name: str, password_hash: str) -> dict:
    """Insert user. Raises ValueError if email already exists."""
    email = email.strip().lower()
    if find_user_by_email(email):
        raise ValueError("Account already exists. Please log in.")
    doc = {
        "email": email,
        "name": name.strip(),
        "password_hash": password_hash,
        "created_at": _now(),
        "updated_at": _now(),
    }
    res = _users().insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialise_user(doc)

def email_exists(email: str) -> bool:
    return find_user_by_email(email) is not None

# ============ SESSIONS ============

def create_session(user_id: str, token_hash: str, expires_at: datetime) -> dict:
    doc = {
        "user_id": str(user_id),
        "token_hash": token_hash,
        "expires_at": expires_at,
        "created_at": _now(),
        "revoked_at": None,
    }
    res = _sessions().insert_one(doc)
    doc["_id"] = res.inserted_id
    return doc

def find_session_by_token_hash(token_hash: str):
    return _sessions().find_one({"token_hash": token_hash, "revoked_at": None})

def revoke_session(token_hash: str) -> bool:
    res = _sessions().update_one(
        {"token_hash": token_hash, "revoked_at": None},
        {"$set": {"revoked_at": _now()}}
    )
    return res.modified_count > 0

def revoke_all_sessions_for_user(user_id: str) -> int:
    res = _sessions().update_many(
        {"user_id": str(user_id), "revoked_at": None},
        {"$set": {"revoked_at": _now()}}
    )
    return res.modified_count