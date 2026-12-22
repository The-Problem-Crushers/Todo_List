"""Login sessions in MongoDB. Only the SHA-256 hash of a token is ever stored."""
from datetime import datetime, timedelta, timezone

from config.db_config import get_collections

SESSION_LIFETIME = timedelta(hours=24)


def create_session(user_id, token_hash):
    now = datetime.now(timezone.utc)
    get_collections()["sessions"].insert_one({
        "token_hash": token_hash,
        "user_id": user_id,
        "created_at": now,
        "expires_at": now + SESSION_LIFETIME,
        "revoked_at": None,
    })


def get_session(token_hash):
    """Return the session, or None if it is unknown, expired or revoked."""
    return get_collections()["sessions"].find_one({
        "token_hash": token_hash,
        "expires_at": {"$gt": datetime.now(timezone.utc)},
        "revoked_at": None,
    })


def revoke_session(token_hash):
    get_collections()["sessions"].update_one(
        {"token_hash": token_hash, "revoked_at": None},
        {"$set": {"revoked_at": datetime.now(timezone.utc)}},
    )
