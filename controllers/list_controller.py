"""Create, show, rename and delete lists.

Each function finds the logged-in user itself, so no page can ask for another
user's data. The functions that change something return an error message, or
None on success.
"""
from controllers.auth_controller import current_user
from models import item_model, list_model
from models.audit_logs import log_event

MAX_NAME_LENGTH = 100

ERROR_LOGIN = "Please log in"
ERROR_EMPTY = "List name is required"
ERROR_TOO_LONG = f"List name must be {MAX_NAME_LENGTH} characters or fewer"
ERROR_NOT_FOUND = "List not found"


def get_lists():
    """Return the user's lists, each with an "open_count". Empty if signed out."""
    user = current_user()
    if user is None:
        return []
    counts = item_model.count_open_items(user["_id"])
    return [
        {**todo_list, "open_count": counts.get(todo_list["_id"], 0)}
        for todo_list in list_model.get_lists(user["_id"])
    ]


def create_list(name):
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    name = (name or "").strip()
    error = _name_error(name)
    if error:
        return error
    list_model.create_list(user["_id"], name)
    return None


def rename_list(list_id, name):
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    name = (name or "").strip()
    error = _name_error(name)
    if error:
        return error
    if not list_model.rename_list(user["_id"], list_id, name):
        return ERROR_NOT_FOUND
    return None


def delete_list(list_id):
    """Delete a list and its items. The page must ask for confirmation first."""
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    if not list_model.delete_list(user["_id"], list_id):
        return ERROR_NOT_FOUND
    audit.log_event(user["_id"], "list.delete", "list", list_id)
    return None


def _name_error(name):
    if not name:
        return ERROR_EMPTY
    if len(name) > MAX_NAME_LENGTH:
        return ERROR_TOO_LONG
    return None
