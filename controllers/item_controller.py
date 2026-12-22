"""Add, show, edit, tick off and delete items.

Each function finds the logged-in user itself, so no page can ask for another
user's data. The functions that change something return an error message, or
None on success.
"""
from controllers.auth_controller import current_user
from models import item_model

MAX_TEXT_LENGTH = 200

ERROR_LOGIN = "Please log in"
ERROR_EMPTY = "Item text is required"
ERROR_TOO_LONG = f"Item text must be {MAX_TEXT_LENGTH} characters or fewer"
ERROR_LIST_NOT_FOUND = "List not found"
ERROR_NOT_FOUND = "Item not found"


def get_items(list_id):
    """Return the items of one of the user's lists. Empty if signed out."""
    user = current_user()
    if user is None:
        return []
    return item_model.get_items(user["_id"], list_id)


def add_item(list_id, text):
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    text = (text or "").strip()
    error = _text_error(text)
    if error:
        return error
    if item_model.create_item(user["_id"], list_id, text) is None:
        return ERROR_LIST_NOT_FOUND
    return None


def edit_item(item_id, text):
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    text = (text or "").strip()
    error = _text_error(text)
    if error:
        return error
    if not item_model.update_item_text(user["_id"], item_id, text):
        return ERROR_NOT_FOUND
    return None


def set_done(item_id, done):
    """Mark an item as done (True) or not done (False)."""
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    if not item_model.set_item_done(user["_id"], item_id, bool(done)):
        return ERROR_NOT_FOUND
    return None


def delete_item(item_id):
    user = current_user()
    if user is None:
        return ERROR_LOGIN
    if not item_model.delete_item(user["_id"], item_id):
        return ERROR_NOT_FOUND
    return None


def _text_error(text):
    if not text:
        return ERROR_EMPTY
    if len(text) > MAX_TEXT_LENGTH:
        return ERROR_TOO_LONG
    return None
