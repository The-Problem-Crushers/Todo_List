
# RULE: View -> Controller -> Model -> DB. Never touch MongoDB here.
# RULE: Every query uses owner_id = user["_id"]
# RULE: Every destructive action asks "Are you sure?"

import streamlit as st
from datetime import date
from views.components import error_box, success_box, empty_state, confirm_delete, open_count_badge, render_item_row_text

def render_dashboard_view(user, list_controller=None, item_controller=None):
    """
    Signature matches app.py: render_dashboard_view(user, list_controller, item_controller)
    Fallback: if controllers are None, import them here (for local testing).
    user: dict with _id as STRING, name, email
    """

    owner_id = str(user["_id"])

    st.title("✅ My To-Do Lists")
    st.caption(f"Logged in as {user.get('email', '')}")

    # --- Load lists + counts (1 call for counts) ---
    try:
        lists = list_controller.get_lists(owner_id)
    except Exception as e:
        error_box("Could not load your lists. Please refresh.")
        print(f"[dashboard] get_lists failed: {e}")
        lists = []

    try:
        counts = list_controller.get_counts_for_lists(owner_id) if hasattr(list_controller, "get_counts_for_lists") else {}
    except Exception:
        counts = {}

    # --- SIDEBAR: Lists ---
    with st.sidebar:
        st.subheader("📋 My Lists")

        # Create List - collapsible so sidebar stays clean on phone
        with st.expander("➕ Create New List", expanded=False):
            with st.form("create_list_form", clear_on_submit=True):
                new_name = st.text_input("List name", placeholder="e.g. Shopping, Study, Work", key="new_list_name")
                create_clicked = st.form_submit_button("Create List", use_container_width=True, type="primary")
            if create_clicked:
                if not new_name or not new_name.strip():
                    error_box("List name is required.")
                else:
                    ok, result = list_controller.create_list(owner_id, new_name.strip())
                    if ok:
                        st.session_state.selected_list_id = str(result["_id"])
                        success_box(f"List '{result['name']}' created!")
                        st.rerun()
                    else:
                        error_box(result if isinstance(result, str) else "Could not create list.")

        st.divider()

        # List buttons
        if not lists:
            st.caption("No lists yet. Create your first list above 👆")
        else:
            for lst in lists:
                lid = str(lst["_id"])
                c = counts.get(lid, {"open": 0, "total": 0})
                badge = open_count_badge(c.get("open", 0), c.get("total", 0))
                is_selected = st.session_state.get("selected_list_id") == lid
                label = f"{'👉 ' if is_selected else ''}{lst['name']}  •  {badge}"
                if st.button(label, key=f"list_{lid}", use_container_width=True, type="primary" if is_selected else "secondary"):
                    st.session_state.selected_list_id = lid
                    st.session_state.editing_list_id = None                  
                    st.rerun()

        st.divider()
       

    # --- MAIN: Selected List ---
    if not lists:
        empty_state(
            "No lists yet",
            "Create your first list in the sidebar 👈\n\nThen add items, tick them off, and they stay saved on any device."
        )
        return

    # Auto-select first list if none selected
    if not st.session_state.get("selected_list_id") or not any(str(l["_id"]) == st.session_state.selected_list_id for l in lists):
        st.session_state.selected_list_id = str(lists[0]["_id"])

    selected_id = st.session_state.selected_list_id
    selected_list = next((l for l in lists if str(l["_id"]) == selected_id), lists[0])
    selected_id = str(selected_list["_id"])

    # --- List Header: Rename + Delete ---
    col_title, col_rename, col_delete = st.columns([3, 1, 1])

    with col_title:
        st.subheader(f"📝 {selected_list['name']}")

    with col_rename:
        if st.button("✏️ Rename", key=f"rename_btn_{selected_id}", use_container_width=True):
            st.session_state.editing_list_id = selected_id
            st.rerun()

    with col_delete:
        # Two-step confirm from components.py
        if confirm_delete("Delete List", f"del_list_{selected_id}"):
            ok, msg = list_controller.delete_list(selected_id, owner_id)
            if ok:
                st.session_state.selected_list_id = None
                success_box("List deleted.")
                st.rerun()
            else:
                error_box(msg if isinstance(msg, str) else "Could not delete list.")

    # Rename form (only when Rename clicked)
    if st.session_state.get("editing_list_id") == selected_id:
        with st.form(f"rename_form_{selected_id}"):
            new_name = st.text_input("New list name", value=selected_list["name"], key=f"rename_input_{selected_id}")
            rc1, rc2 = st.columns(2)
            with rc1:
                save = st.form_submit_button("Save", type="primary", use_container_width=True)
            with rc2:
                cancel = st.form_submit_button("Cancel", use_container_width=True)
        if save:
            if not new_name or not new_name.strip():
                error_box("List name is required.")
            else:
                ok, msg = list_controller.rename_list(selected_id, owner_id, new_name.strip())
                if ok:
                    st.session_state.editing_list_id = None
                    success_box("List renamed!")
                    st.rerun()
                else:
                    error_box(msg if isinstance(msg, str) else "Could not rename list.")
        if cancel:
            st.session_state.editing_list_id = None
            st.rerun()

    st.divider()

    # --- Filter: All / Open / Done ---
    f1, f2, f3 = st.columns(3)
    with f1:
        if st.button("All", use_container_width=True, type="primary" if st.session_state.get("list_filter", "All") == "All" else "secondary"):
            st.session_state.list_filter = "All"
            st.rerun()
    with f2:
        if st.button("Open", use_container_width=True, type="primary" if st.session_state.get("list_filter") == "Open" else "secondary"):
            st.session_state.list_filter = "Open"
            st.rerun()
    with f3:
        if st.button("Done", use_container_width=True, type="primary" if st.session_state.get("list_filter") == "Done" else "secondary"):
            st.session_state.list_filter = "Done"
            st.rerun()

    # --- Add Item ---
    with st.form(f"add_item_form_{selected_id}", clear_on_submit=True):
        c_text, c_date, c_add = st.columns([4, 2, 1])
        with c_text:
            new_text = st.text_input("New item", placeholder="Add a task...", label_visibility="collapsed", key=f"new_item_{selected_id}")
        with c_date:
            due = st.date_input("Due date", value=None, key=f"due_{selected_id}", label_visibility="collapsed")
        with c_add:
            add_clicked = st.form_submit_button("➕ Add", use_container_width=True, type="primary")
    if add_clicked:
        if not new_text or not new_text.strip():
            error_box("Item text is required.")
        else:
            due_str = due.isoformat() if isinstance(due, date) else None
            ok, result = item_controller.create_item(selected_id, owner_id, new_text.strip(), due_str)
            if ok:
                success_box("Task created successfully")
                st.rerun()
            else:
                error_box(result if isinstance(result, str) else "Could not add item.")

    st.write("")

    # --- Items List ---
    filter_by = st.session_state.get("list_filter", "All")
    try:
        items = item_controller.get_items(selected_id, owner_id, filter_by)
    except Exception as e:
        error_box("Could not load items. Please refresh.")
        print(f"[dashboard] get_items failed: {e}")
        items = []

    if not items:
        if filter_by == "All":
            empty_state("No items yet", "Add your first item above 👆\n\nTip: Add a due date - overdue items turn red 🔴")
        else:
            empty_state(f"No {filter_by.lower()} items", f"Switch filter to All to see everything.")
        return

    # Open count header
    open_items = [i for i in items if not i.get("is_done")]
    done_items = [i for i in items if i.get("is_done")]
    st.caption(f"{len(open_items)} open • {len(done_items)} done • {len(items)} total")

    # Render each item: checkbox | text | edit | delete
    for item in items:
        iid = str(item["_id"])
        is_done = bool(item.get("is_done"))
        is_editing = st.session_state.get("editing_item_id") == iid

        # Editing mode: show text input + Save/Cancel
        if is_editing:
            with st.form(f"edit_item_form_{iid}", clear_on_submit=False):
                new_text = st.text_input("Edit item", value=item.get("text", ""), key=f"edit_input_{iid}")
                ec1, ec2 = st.columns(2)
                with ec1:
                    save_item = st.form_submit_button("Save", type="primary", use_container_width=True)
                with ec2:
                    cancel_item = st.form_submit_button("Cancel", use_container_width=True)
            if save_item:
                if not new_text or not new_text.strip():
                    error_box("Item text is required.")
                else:
                    ok, msg = item_controller.update_item_text(iid, selected_id, owner_id, new_text.strip())
                    if ok:
                        st.session_state.editing_item_id = None
                        st.rerun()
                    else:
                        error_box(msg if isinstance(msg, str) else "Could not update item.")
            if cancel_item:
                st.session_state.editing_item_id = None
                st.rerun()
            continue

        # Normal row
        c_check, c_text, c_edit, c_del = st.columns([0.5, 5, 1, 1])

        with c_check:
            # Checkbox = toggle. Unique key per item.
            checked = st.checkbox(
                label="completed",
                value=is_done,
                key=f"check_{iid}",
                label_visibility="collapsed",
            )
            # If checkbox changed vs DB, call toggle
            if checked != is_done:
                ok, _ = item_controller.toggle_item(iid, selected_id, owner_id)
                if ok:
                    success_box("Item updated")
                    st.rerun()
                else:
                    error_box("Could not update item.")

        with c_text:
            # Strikethrough + overdue badge via components.py
            st.markdown(render_item_row_text(item))

        with c_edit:
            if st.button("✏️ edit", key=f"edit_{iid}", use_container_width=True):
                st.session_state.editing_item_id = iid
                st.rerun()

        with c_del:
            if confirm_delete("Delete Item",f"delete_item_{iid}"):
                ok, msg = item_controller.delete_item(iid, selected_id, owner_id)
                if ok:
                    success_box("Item deleted successfully")
                    st.rerun()
                else:
                    error_box(msg if isinstance(msg, str) else "Could not delete item.")

    # --- Footer: Clear Completed (stretch, only if done items exist) ---
    if done_items and hasattr(item_controller, "clear_completed"):
        st.divider()
        if confirm_delete("🧹 Clear Completed", "Remove all items marked done?"):
            ok, msg = item_controller.clear_completed(selected_id, owner_id)
            if ok:
                success_box("Completed items cleared.")
                st.rerun()
            else:
                error_box(msg if isinstance(msg, str) else "Could not clear completed.")