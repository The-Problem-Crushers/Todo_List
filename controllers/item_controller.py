# controllers/item_controller.py
# OWNER: CS Postgrad - v2 REFACTORED
# RULE: No MongoClient, no get_db() here. Model only.
# RULE: EVERY function checks list belongs to user FIRST via _check_list_owns().
# RULE: Every return (True, data) / (False, "UI error"). get_items returns list[dict] or [].
# RULE: Never crash on ObjectId vs dict - normalise always.

from bson import ObjectId
from models import item_model, list_model
from services.audit import log_item_create, log_item_update, log_item_toggle, log_item_delete
from services.security import is_valid_item_text

# --- Guards ---

def _check_list_owns(list_id: str, owner_id: str) -> tuple[bool, str]:
    if not list_id or not owner_id:
        return False, "List not found."
    try:
        if list_model.list_belongs_to_user(str(list_id), str(owner_id)):
            return True, ""
        return False, "List not found."
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] _check_list_owns failed: {e}")
        return False, "Could not verify list. Please try again."

def _check_item_owns(item_id: str, list_id: str, owner_id: str) -> tuple[bool, dict | str]:
    ok, err = _check_list_owns(list_id, owner_id)
    if not ok:
        return False, err
    if not item_id:
        return False, "Item not found."
    try:
        item = item_model.get_item(str(item_id), str(list_id), str(owner_id))
        if not item or not isinstance(item, dict):
            return False, "Item not found."
        return True, item
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] _check_item_owns failed: {e}")
        return False, "Could not verify item. Please try again."

# --- READ ---

def get_items(list_id: str, owner_id: str, filter_by: str = "All") -> list[dict]:
    ok, _ = _check_list_owns(list_id, owner_id)
    if not ok:
        return []
    if filter_by not in ("All", "Open", "Done"):
        filter_by = "All"
    try:
        items = item_model.get_items(str(list_id), str(owner_id), filter_by)
        if not isinstance(items, list):
            return []
        return [i for i in items if isinstance(i, dict)]
    except Exception as e:
        print(f"[item_controller] get_items failed: {e}")
        return []

def get_item(item_id: str, list_id: str, owner_id: str) -> dict | None:
    ok, result = _check_item_owns(item_id, list_id, owner_id)
    return result if ok else None

# --- CREATE ---

def create_item(list_id: str, owner_id: str, text: str, due_date=None) -> tuple[bool, dict | str]:
    ok, err = _check_list_owns(list_id, owner_id)
    if not ok:
        return False, err
    text = (text or "").strip()
    if not is_valid_item_text(text):
        return False, "Item must be 1-500 characters."
    try:
        item = item_model.create_item(str(list_id), str(owner_id), text, due_date)
        if isinstance(item, ObjectId):
            item = item_model.get_item(str(item), str(list_id), str(owner_id))
            if not item:
                return False, "Item created but could not be loaded. Please refresh."
        if not isinstance(item, dict):
            return False, "Could not add item. Please try again."
        try:
            log_item_create(str(owner_id), str(item.get("_id", "")), str(list_id), text)
        except Exception:
            pass
        return True, item
    except ValueError as e:
        return False, str(e)
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] create_item failed: {e}")
        import traceback; traceback.print_exc()
        return False, "Could not add item. Please try again."

# --- UPDATE ---

def update_item_text(item_id: str, list_id: str, owner_id: str, new_text: str) -> tuple[bool, str]:
    ok, result = _check_item_owns(item_id, list_id, owner_id)
    if not ok:
        return False, result if isinstance(result, str) else "Item not found."
    old_text = result.get("text", "")
    new_text = (new_text or "").strip()
    if not is_valid_item_text(new_text):
        return False, "Item must be 1-500 characters."
    if new_text == old_text:
        return True, "No changes."
    try:
        if not item_model.update_item_text(str(item_id), str(list_id), str(owner_id), new_text):
            return False, "Item not found."
        try:
            log_item_update(str(owner_id), str(item_id), old_text, new_text)
        except Exception:
            pass
        return True, "Item updated."
    except ValueError as e:
        return False, str(e)
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] update_item_text failed: {e}")
        return False, "Could not update item."

def toggle_item(item_id: str, list_id: str, owner_id: str) -> tuple[bool, dict | str]:
    ok, result = _check_item_owns(item_id, list_id, owner_id)
    if not ok:
        return False, result if isinstance(result, str) else "Item not found."
    old_done = bool(result.get("is_done"))
    try:
        updated = item_model.toggle_item(str(item_id), str(list_id), str(owner_id))
        if isinstance(updated, ObjectId):
            updated = item_model.get_item(str(item_id), str(list_id), str(owner_id))
        if updated is True:  # Old model returned bool
            updated = item_model.get_item(str(item_id), str(list_id), str(owner_id))
        if not updated or not isinstance(updated, dict):
            return False, "Item not found."
        try:
            log_item_toggle(str(owner_id), str(item_id), old_done, bool(updated.get("is_done")))
        except Exception:
            pass
        return True, updated
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] toggle_item failed: {e}")
        return False, "Could not update item."

def set_item_done(item_id: str, list_id: str, owner_id: str, is_done: bool) -> tuple[bool, str]:
    ok, result = _check_item_owns(item_id, list_id, owner_id)
    if not ok:
        return False, result if isinstance(result, str) else "Item not found."
    try:
        if not item_model.set_item_done(str(item_id), str(list_id), str(owner_id), bool(is_done)):
            return False, "Item not found."
        return True, "Item updated."
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] set_item_done failed: {e}")
        return False, "Could not update item."

def update_item_due_date(item_id: str, list_id: str, owner_id: str, due_date) -> tuple[bool, str]:
    ok, result = _check_item_owns(item_id, list_id, owner_id)
    if not ok:
        return False, result if isinstance(result, str) else "Item not found."
    try:
        if not item_model.update_item_due_date(str(item_id), str(list_id), str(owner_id), due_date):
            return False, "Item not found."
        return True, "Due date updated."
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] update_item_due_date failed: {e}")
        return False, "Could not update due date."

# --- DELETE ---

def delete_item(item_id: str, list_id: str, owner_id: str) -> tuple[bool, str]:
    ok, result = _check_item_owns(item_id, list_id, owner_id)
    if not ok:
        return False, result if isinstance(result, str) else "Item not found."
    old_text = result.get("text", "")
    try:
        if not item_model.delete_item(str(item_id), str(list_id), str(owner_id)):
            return False, "Item not found."
        try:
            log_item_delete(str(owner_id), str(item_id), old_text)
        except Exception:
            pass
        return True, "Item deleted."
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] delete_item failed: {e}")
        return False, "Could not delete item."

def clear_completed(list_id: str, owner_id: str) -> tuple[bool, str]:
    ok, err = _check_list_owns(list_id, owner_id)
    if not ok:
        return False, err
    try:
        count = item_model.clear_completed(str(list_id), str(owner_id))
        return True, f"Cleared {count or 0} completed item(s)."
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[item_controller] clear_completed failed: {e}")
        return False, "Could not clear completed items."