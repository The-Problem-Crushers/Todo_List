# models/list_model.py
# OWNER: Dumisani - Co-Lead / Lead Dev
# CONTRACT: Only file that touches `lists` collection.
# Returns: dict with string _id / owner_id, created_at as ISO string.
# NEVER returns ObjectId. NEVER returns raw datetime.

from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId
from config.db_config import get_db

def _lists():
    db = get_db()
    if db is None:
        raise ConnectionError("Database not connected.")
    return db["lists"]

def _now():
    return datetime.now(timezone.utc)

def _to_object_id(id_str):
    if isinstance(id_str, ObjectId):
        return id_str
    try:
        return ObjectId(str(id_str))
    except (InvalidId, TypeError, ValueError):
        return None

def _serialise(doc):
    if not doc or isinstance(doc, ObjectId):
        return None
    out = dict(doc)
    out["_id"] = str(out["_id"])
    out["owner_id"] = str(out.get("owner_id", ""))
    out["name"] = out.get("name", "")
    for k in ("created_at", "updated_at"):
        v = out.get(k)
        out[k] = v.isoformat() if isinstance(v, datetime) else v
    return out

def list_belongs_to_user(list_id: str, owner_id: str) -> bool:
    oid = _to_object_id(list_id)
    if not oid or not owner_id:
        return False
    return _lists().find_one({"_id": oid, "owner_id": str(owner_id)}, {"_id": 1}) is not None

# --- READ ---

def get_lists(owner_id: str) -> list[dict]:
    if not owner_id:
        return []
    cursor = _lists().find({"owner_id": str(owner_id)}).sort("created_at", 1)
    return [s for s in (_serialise(d) for d in cursor) if s is not None]

def get_list(list_id: str, owner_id: str) -> dict | None:
    oid = _to_object_id(list_id)
    if not oid or not owner_id:
        return None
    return _serialise(_lists().find_one({"_id": oid, "owner_id": str(owner_id)}))

def get_counts_for_lists(owner_id: str) -> dict[str, dict]:
    """
    Dashboard sidebar badges: {list_id: {"total": X, "open": Y, "done": Z}}
    Uses items collection - single aggregation, fast.
    """
    if not owner_id:
        return {}
    db = get_db()
    if db is None:
        raise ConnectionError("Database not connected.")
    # Start with 0 for every list (even empty lists show 0)
    result = {str(l["_id"]): {"total": 0, "open": 0, "done": 0} for l in get_lists(owner_id)}
    pipeline = [
        {"$match": {"owner_id": str(owner_id)}},
        {"$group": {
            "_id": {"list_id": "$list_id", "is_done": "$is_done"},
            "count": {"$sum": 1}
        }}
    ]
    for row in db["items"].aggregate(pipeline):
        lid = str(row["_id"]["list_id"])
        if lid not in result:
            result[lid] = {"total": 0, "open": 0, "done": 0}
        result[lid]["total"] += row["count"]
        if row["_id"]["is_done"]:
            result[lid]["done"] += row["count"]
        else:
            result[lid]["open"] += row["count"]
    return result

def get_open_count(list_id: str, owner_id: str) -> int:
    if not list_belongs_to_user(list_id, owner_id):
        return 0
    db = get_db()
    return db["items"].count_documents({"list_id": str(list_id), "owner_id": str(owner_id), "is_done": False})

# --- CREATE ---

def create_list(owner_id: str, name: str) -> dict:
    name = (name or "").strip()
    if not name:
        raise ValueError("List name is required.")
    if len(name) > 100:
        raise ValueError("List name must be 100 characters or less.")
    doc = {"owner_id": str(owner_id), "name": name, "created_at": _now(), "updated_at": _now()}
    res = _lists().insert_one(doc)
    doc["_id"] = res.inserted_id
    serialised = _serialise(doc)
    if not isinstance(serialised, dict):
        raise RuntimeError("Failed to serialise created list.")
    return serialised

# --- UPDATE ---

def rename_list(list_id: str, owner_id: str, new_name: str) -> bool:
    new_name = (new_name or "").strip()
    if not new_name or len(new_name) > 100:
        raise ValueError("List name must be 1-100 characters.")
    oid = _to_object_id(list_id)
    if not oid:
        return False
    res = _lists().update_one(
        {"_id": oid, "owner_id": str(owner_id)},
        {"$set": {"name": new_name, "updated_at": _now()}}
    )
    return res.matched_count > 0

# --- DELETE ---

def delete_list(list_id: str, owner_id: str) -> bool:
    oid = _to_object_id(list_id)
    if not oid:
        return False
    # Cascade FIRST - import inside function to avoid circular import (item_model imports list_model)
    from models import item_model
    item_model.delete_items_for_list(str(list_id), str(owner_id))
    res = _lists().delete_one({"_id": oid, "owner_id": str(owner_id)})
    return res.deleted_count > 0