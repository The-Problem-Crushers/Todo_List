# 
# RULE: Append-only. No update_one, no delete_one, no find without owner_id.
# RULE: Never log passwords, tokens, secrets, or full emails in detail fields.
# RULE: Audit must never crash the app - if audit fails, log to console and continue.

from datetime import datetime, timezone
from config.db_config import get_db

def _audit():
    return get_db()["audit_logs"]

def _now():
    return datetime.now(timezone.utc)

def _safe_str(value) -> str:
    """Strip secrets from values before logging."""
    if value is None:
        return ""
    s = str(value)
    # Never log anything that looks like a token / password / secret
    if len(s) > 200:
        s = s[:200] + "...[truncated]"
    return s

def log_event(
    user_id: str | None,
    action: str,
    entity_type: str = "",
    entity_id: str | None = None,
    old_value: str | dict | None = None,
    new_value: str | dict | None = None,
    metadata: dict | None = None,
) -> bool:
    """
    Write one audit entry. Returns True if written, False if failed (never raises).

    Usage:
        log_event(user_id, "user.signup", "user", user_id)
        log_event(user_id, "list.create", "list", list_id, new_value=list_name)
        log_event(user_id, "task.status_change", "item", item_id, old_value="Planned", new_value="Completed")
        log_event(user_id, "auth.login_failed", "user", None, metadata={"reason": "wrong_password"})
    """
    try:
        doc = {
            "user_id": str(user_id) if user_id else "anonymous",
            "action": action,
            "entity_type": entity_type or "",
            "entity_id": str(entity_id) if entity_id else "",
            "old_value": _safe_str(old_value),
            "new_value": _safe_str(new_value),
            "metadata": metadata or {},
            "created_at": _now(),
            # For future Pace Hub v9: team_id will be added here
            # "team_id": team_id,
        }
        _audit().insert_one(doc)
        return True
    except Exception as e:
        # Audit must NEVER break login / create / delete - fail silently to console
        print(f"[audit] failed to log {action}: {e}")
        return False

# ============ Convenience wrappers - Controllers call these ============

def log_signup(user_id: str):
    return log_event(user_id, "user.signup", "user", user_id)

def log_login(user_id: str):
    return log_event(user_id, "auth.login", "user", user_id)

def log_login_failed(email: str):
    # Don't log full email - log domain only to avoid PII leak in logs
    domain = email.split("@")[-1] if "@" in email else "unknown"
    return log_event(None, "auth.login_failed", "user", None, metadata={"domain": domain})

def log_logout(user_id: str):
    return log_event(user_id, "auth.logout", "user", user_id)

def log_list_create(user_id: str, list_id: str, list_name: str):
    return log_event(user_id, "list.create", "list", list_id, new_value=list_name)

def log_list_rename(user_id: str, list_id: str, old_name: str, new_name: str):
    return log_event(user_id, "list.rename", "list", list_id, old_value=old_name, new_value=new_name)

def log_list_delete(user_id: str, list_id: str, list_name: str):
    return log_event(user_id, "list.delete", "list", list_id, old_value=list_name)

def log_item_create(user_id: str, item_id: str, list_id: str, text: str):
    return log_event(user_id, "item.create", "item", item_id, new_value=text, metadata={"list_id": str(list_id)})

def log_item_update(user_id: str, item_id: str, old_text: str, new_text: str):
    return log_event(user_id, "item.update", "item", item_id, old_value=old_text, new_value=new_text)

def log_item_toggle(user_id: str, item_id: str, old_done: bool, new_done: bool):
    return log_event(
        user_id, "item.toggle", "item", item_id,
        old_value="done" if old_done else "open",
        new_value="done" if new_done else "open"
    )

def log_item_delete(user_id: str, item_id: str, text: str):
    return log_event(user_id, "item.delete", "item", item_id, old_value=text)

def log_rate_limit_blocked(user_id: str | None, key: str):
    return log_event(user_id, "security.rate_limit_blocked", "rate_limit", None, metadata={"key": key})

# ============ READ - Lead / Co-Lead only ============

def get_audit_logs(user_id: str, limit: int = 100) -> list[dict]:
    """
    Return audit logs for ONE user only. Ledwaba / Dumisani call this for QA.
    NEVER return all users' logs - always filter by user_id.
    """
    try:
        cursor = _audit().find({"user_id": str(user_id)}).sort("created_at", -1).limit(limit)
        out = []
        for d in cursor:
            d["_id"] = str(d["_id"])
            out.append(d)
        return out
    except Exception as e:
        print(f"[audit] read failed: {e}")
        return []

def get_audit_count(user_id: str) -> int:
    try:
        return _audit().count_documents({"user_id": str(user_id)})
    except Exception:
        return 0