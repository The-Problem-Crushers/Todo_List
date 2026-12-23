# models/item_model.py
# OWNER: Dumisani - Co-Lead / Lead Dev
# CONTRACT: Only file that touches `items` collection.
# Returns: dict with string _id/list_id/owner_id, due_date "YYYY-MM-DD" or None, is_overdue bool.
# NEVER returns ObjectId. NEVER returns raw datetime.

from datetime import datetime, timezone, date
from bson import ObjectId
from bson.errors import InvalidId
from config.db_config import get_db
from models import list_model

def _items():
    db = get_db()
    if db is None:
        raise ConnectionError("Database not connected.")
    return db["items"]

def _now():
    return datetime.now(timezone.utc)

def _to_object_id(id_str):
    if isinstance(id_str, ObjectId):
        return id_str
    try:
        return ObjectId(str(id_str))
    except (InvalidId, TypeError, ValueError):
        return None

def _parse_due_date(value):
    """Dashboard sends date / "YYYY-MM-DD" / None -> datetime midnight UTC or None."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        try:
            p = datetime.strptime(value, "%Y-%m-%d")
            return datetime(p.year, p.month, p.day, tzinfo=timezone.utc)
        except ValueError:
            return None
    return None

def _serialise(doc):
    if not doc or isinstance(doc, ObjectId):
        return None
    out = dict(doc)
    out["_id"] = str(out["_id"])
    out["list_id"] = str(out.get("list_id", ""))
    out["owner_id"] = str(out.get("owner_id", ""))
    out["text"] = out.get("text", "")
    out["is_done"] = bool(out.get("is_done", False))
    raw_due = out.get("due_date")
    due_str = None
    if isinstance(raw_due, datetime):
        due_str = raw_due.date().isoformat()
    elif isinstance(raw_due, date):
        due_str = raw_due.isoformat()
    elif isinstance(raw_due, str) and raw_due.strip():
        due_str = raw_due.strip()[:10]
    out["due_date"] = due_str
    is_overdue = False
    if due_str and not out["is_done"]:
        try:
            is_overdue = date.fromisoformat(due_str) < date.today()
        except ValueError:
            is_overdue = False
    out["is_overdue"] = is_overdue
    for k in ("created_at", "updated_at", "completed_at"):
        v = out.get(k)
        out[k] = v.isoformat() if isinstance(v, datetime) else v
    return out

def _list_belongs(list_id: str, owner_id: str) -> bool:
    try:
        return list_model.list_belongs_to_user(str(list_id), str(owner_id))
    except Exception:
        return False

def item_belongs_to_user(item_id: str, list_id: str, owner_id: str) -> bool:
    oid = _to_object_id(item_id)
    if not oid:
        return False
    return _items().find_one({"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)}, {"_id": 1}) is not None

# --- READ ---

def get_items(list_id: str, owner_id: str, filter_by: str = "All") -> list[dict]:
    if not list_id or not owner_id:
        return []
    if not _list_belongs(list_id, owner_id):
        return []
    query = {"list_id": str(list_id), "owner_id": str(owner_id)}
    if filter_by == "Open":
        query["is_done"] = False
    elif filter_by == "Done":
        query["is_done"] = True
    cursor = _items().find(query).sort("created_at", 1)
    items = [s for s in (_serialise(d) for d in cursor) if s is not None]
    # Sort: Open first, due_date (None last), created_at
    items.sort(key=lambda i: (i.get("is_done", False), i.get("due_date") or "9999-12-31", i.get("created_at") or ""))
    return items

def get_item(item_id: str, list_id: str, owner_id: str) -> dict | None:
    oid = _to_object_id(item_id)
    if not oid:
        return None
    return _serialise(_items().find_one({"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)}))

# --- CREATE ---

def create_item(list_id: str, owner_id: str, text: str, due_date=None) -> dict:
    text = (text or "").strip()
    if not text:
        raise ValueError("Item text is required.")
    if len(text) > 500:
        raise ValueError("Item must be 500 characters or less.")
    if not _list_belongs(list_id, owner_id):
        raise ValueError("List not found.")
    doc = {
        "list_id": str(list_id), "owner_id": str(owner_id), "text": text,
        "is_done": False, "due_date": _parse_due_date(due_date),
        "created_at": _now(), "updated_at": _now(), "completed_at": None,
    }
    res = _items().insert_one(doc)
    doc["_id"] = res.inserted_id
    serialised = _serialise(doc)
    if not isinstance(serialised, dict):
        raise RuntimeError("Failed to serialise created item.")
    return serialised

# --- UPDATE ---

def update_item_text(item_id: str, list_id: str, owner_id: str, new_text: str) -> bool:
    new_text = (new_text or "").strip()
    if not new_text or len(new_text) > 500:
        raise ValueError("Item must be 1-500 characters.")
    oid = _to_object_id(item_id)
    if not oid:
        return False
    res = _items().update_one(
        {"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)},
        {"$set": {"text": new_text, "updated_at": _now()}}
    )
    return res.matched_count > 0

def toggle_item(item_id: str, list_id: str, owner_id: str) -> dict | None:
    """Returns updated dict or None. Controller does updated.get('is_done') - must be dict."""
    oid = _to_object_id(item_id)
    if not oid:
        return None
    current = _items().find_one({"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)})
    if not current:
        return None
    new_done = not bool(current.get("is_done", False))
    _items().update_one(
        {"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)},
        {"$set": {"is_done": new_done, "updated_at": _now(), "completed_at": _now() if new_done else None}}
    )
    return _serialise(_items().find_one({"_id": oid}))

def set_item_done(item_id: str, list_id: str, owner_id: str, is_done: bool) -> bool:
    oid = _to_object_id(item_id)
    if not oid:
        return False
    res = _items().update_one(
        {"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)},
        {"$set": {"is_done": bool(is_done), "updated_at": _now(), "completed_at": _now() if is_done else None}}
    )
    return res.matched_count > 0

def update_item_due_date(item_id: str, list_id: str, owner_id: str, due_date) -> bool:
    oid = _to_object_id(item_id)
    if not oid:
        return False
    res = _items().update_one(
        {"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)},
        {"$set": {"due_date": _parse_due_date(due_date), "updated_at": _now()}}
    )
    return res.matched_count > 0

# --- DELETE ---

def delete_item(item_id: str, list_id: str, owner_id: str) -> bool:
    oid = _to_object_id(item_id)
    if not oid:
        return False
    res = _items().delete_one({"_id": oid, "list_id": str(list_id), "owner_id": str(owner_id)})
    return res.deleted_count > 0

def clear_completed(list_id: str, owner_id: str) -> int:
    if not _list_belongs(list_id, owner_id):
        return 0
    res = _items().delete_many({"list_id": str(list_id), "owner_id": str(owner_id), "is_done": True})
    return res.deleted_count

def delete_items_for_list(list_id: str, owner_id: str) -> int:
    """Called by list_model.delete_list cascade."""
    res = _items().delete_many({"list_id": str(list_id), "owner_id": str(owner_id)})
    return res.deleted_count