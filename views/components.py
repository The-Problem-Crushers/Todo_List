
import streamlit as st

def error_box(message: str):
    if message:
        st.error(f"⚠️ {message}")

def success_box(message: str):
    if message:
        st.success(f"✅ {message}")

def info_box(message: str):
    if message:
        st.info(message)

def empty_state(title: str, hint: str):
    """Empty screen - must always tell user what to do next."""
    st.info(f"**{title}**\n\n{hint}")

def open_count_badge(open_n: int, total: int) -> str:
    """Sidebar badge: '3 open' / 'All done 🎉' / 'No items'"""
    if total == 0:
        return "No items"
    if open_n == 0:
        return "All done 🎉"
    return f"{open_n} open"

def confirm_delete(label: str, key: str) -> bool:
    """
    Two-step delete: 1st click asks, 2nd confirms.
    Usage: if confirm_delete("Delete List", f"del_list_{list_id}"): do_delete()
    Returns True only on Yes click.
    """
    state_key = f"confirm_{key}"
    if state_key not in st.session_state:
        if st.button(f"🗑️ {label}", key=f"btn_{key}", use_container_width=True):
            st.session_state[state_key] = True
            st.rerun()
        return False

    st.warning(f"Are you sure you want to {label.lower()}? This cannot be undone.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Yes, Delete", key=f"yes_{key}", type="primary", use_container_width=True):
            del st.session_state[state_key]
            return True
    with c2:
        if st.button("Cancel", key=f"no_{key}", use_container_width=True):
            del st.session_state[state_key]
            st.rerun()
    return False

def due_badge(item: dict) -> str:
    """Returns badge text for due date / overdue. Empty string if no due date."""
    due = item.get("due_date")
    if not due:
        return ""
    if item.get("is_done"):
        return f"📅 {due}"
    if item.get("is_overdue"):
        return f"🔴 Overdue • {due}"
    return f"📅 {due}"

def render_item_row_text(item: dict) -> str:
    """
    Text for item row: strikethrough if done, overdue prefix if overdue.
    Streamlit markdown supports ~~strikethrough~~
    """
    text = item.get("text", "")
    if item.get("is_done"):
        text = f"~~{text}~~"
    badge = due_badge(item)
    if badge:
        text = f"{text}  •  {badge}"
    return text