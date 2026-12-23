# controllers/list_controller.py
# OWNER: CS Postgrad
# RULE: No MongoClient, no get_db(), no _lists() here. Model only.
# RULE: Every function takes owner_id. Every return (True, data) / (False, "UI error")
# RULE: No Streamlit UI here.

from bson import ObjectId
from models import list_model
from services.audit import log_list_create, log_list_rename, log_list_delete
from services.security import is_valid_list_name

def get_lists(owner_id: str) -> list[dict]:
    if not owner_id:
        return []
    try:
        return list_model.get_lists(str(owner_id))
    except Exception as e:
        print(f"[list_controller] get_lists failed: {e}")
        return []

def get_list(list_id: str, owner_id: str) -> dict | None:
    if not list_id or not owner_id:
        return None
    try:
        return list_model.get_list(str(list_id), str(owner_id))
    except Exception as e:
        print(f"[list_controller] get_list failed: {e}")
        return None

def get_counts_for_lists(owner_id: str) -> dict[str, dict]:
    if not owner_id:
        return {}
    try:
        return list_model.get_counts_for_lists(str(owner_id))
    except Exception as e:
        print(f"[list_controller] get_counts failed: {e}")
        return {}

def create_list(owner_id: str, name: str) -> tuple[bool, dict | str]:
    if not owner_id:
        return False, "Please log in again."
    name = (name or "").strip()
    if not is_valid_list_name(name):
        return False, "List name must be 1-100 characters."
    try:
        lst = list_model.create_list(str(owner_id), name)
        if isinstance(lst, ObjectId):  # Defensive - old model bug
            lst = list_model.get_list(str(lst), str(owner_id))
            if not lst:
                return False, "List created but could not be loaded. Please refresh."
        if not isinstance(lst, dict):
            return False, "Could not create list. Please try again."
        try:
            log_list_create(str(owner_id), str(lst.get("_id", "")), lst.get("name", ""))
        except Exception:
            pass
        return True, lst
    except ValueError as e:
        return False, str(e)
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[list_controller] create_list failed: {e}")
        return False, "Could not create list. Please try again."

def rename_list(list_id: str, owner_id: str, new_name: str) -> tuple[bool, str]:
    if not list_id or not owner_id:
        return False, "List not found."
    new_name = (new_name or "").strip()
    if not is_valid_list_name(new_name):
        return False, "List name must be 1-100 characters."
    try:
        old = list_model.get_list(str(list_id), str(owner_id))
        if not old:
            return False, "List not found."
        if old.get("name") == new_name:
            return True, "No changes."
        ok = list_model.rename_list(str(list_id), str(owner_id), new_name)
        if not ok:
            return False, "List not found."
        try:
            log_list_rename(str(owner_id), str(list_id), old.get("name", ""), new_name)
        except Exception:
            pass
        return True, "List renamed."
    except ValueError as e:
        return False, str(e)
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[list_controller] rename_list failed: {e}")
        return False, "Could not rename list."

def delete_list(list_id: str, owner_id: str) -> tuple[bool, str]:
    if not list_id or not owner_id:
        return False, "List not found."
    try:
        old = list_model.get_list(str(list_id), str(owner_id))
        if not old:
            return False, "List not found."
        ok = list_model.delete_list(str(list_id), str(owner_id))
        if not ok:
            return False, "List not found."
        try:
            log_list_delete(str(owner_id), str(list_id), old.get("name", ""))
        except Exception:
            pass
        return True, "List deleted."
    except ConnectionError:
        return False, "Database not connected. Please try again."
    except Exception as e:
        print(f"[list_controller] delete_list failed: {e}")
        return False, "Could not delete list."