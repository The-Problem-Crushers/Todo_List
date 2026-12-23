# app.py
# OWNER: Dumisani - Co-Lead / Lead Dev / System Engineer
# The Problem Crushers - Todo_List
# RULE: No business logic here. Only routing + session + layout + error boundary.
# RULE: No MongoDB here. No bcrypt here. No forms here.
# Controllers do logic. Models do DB. Views do UI.

import traceback
import streamlit as st

# --- Imports: Controllers ---
# EE owns auth_controller. CS Postgrad owns list/item controllers.
# Import inside try so app still shows a useful error if a teammate hasn't pushed yet.
try:
    from controllers import auth_controller
except Exception as e:
    auth_controller = None
    _auth_import_error = e
else:
    _auth_import_error = None

try:
    from controllers import list_controller
except Exception:
    list_controller = None

try:
    from controllers import item_controller
except Exception:
    item_controller = None

# --- Imports: Views ---
try:
    from views.auth_view import render_auth_view
except Exception as e:
    render_auth_view = None
    _auth_view_error = e
else:
    _auth_view_error = None

try:
    from views.dashboard_view import render_dashboard_view
except Exception as e:
    render_dashboard_view = None
    _dashboard_view_error = e
else:
    _dashboard_view_error = None

# ============================================================
# SESSION STATE
# ============================================================

def _init_session_state():
    defaults = {
        "user": None,              # dict: {_id, email, name} - set after login
        "session_token": None,     # raw token, NEVER stored in DB
        "selected_list_id": None,  # str(ObjectId) of current list
        "auth_mode": "Login",      # Login / Sign Up toggle in auth_view
        "list_filter": "All",      # All / Open / Done - dashboard filter
        "show_create_list": False,
        "editing_list_id": None,
        "editing_item_id": None,
        "confirm_delete_list_id": None,
        "confirm_delete_item_id": None,
        "_last_error": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

def _clear_auth_state():
    st.session_state["user"] = None
    st.session_state["session_token"] = None
    st.session_state["selected_list_id"] = None

# ============================================================
# SESSION RESTORE - Persists across refresh
# ============================================================

def _restore_session() -> dict | None:
    """
    Called on EVERY rerun, before routing.
    Order:
    1. If user already in session_state -> return it (fast path, no DB hit)
    2. Else if token in session_state -> validate it
    3. Else if token in URL (?session=) -> validate it, restore session_state
    4. Else -> None (show login)
    Returns user dict or None.
    """
    # 1. Fast path - already logged in this rerun
    user = st.session_state.get("user")
    if user:
        return user

    # 2. Token in memory (e.g. just logged in, before rerun cleared it - rare)
    token = st.session_state.get("session_token")
    
    if not token:
        return None
    # Validate against DB: checks revoked + expired + user exists
    from controllers import auth_controller as ac
    restored_user = ac.validate_session(str(token))
    if not restored_user:
        # Token invalid / expired / revoked - clean up URL + state
        st.session_state["session_token"] = None
        st.session_state["user"] = None
    
        return None

    # Success - restore both so next rerun hits fast path
    st.session_state["session_token"] = token
    st.session_state["user"] = restored_user
    return restored_user

def _normalise_user(user: dict) -> dict:
    """Ensure user has string _id, name, email - views/controllers expect strings."""
    if not isinstance(user, dict):
        return user
    out = dict(user)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    # Don't leak password_hash to views
    out.pop("password_hash", None)
    out.pop("password", None)
    return out

# ============================================================
# CONTROLLER HEALTH CHECK - For Dumisani debugging
# ============================================================

def _check_controllers() -> list[str]:
    """Return list of missing/broken modules. Shown only in sidebar for dev."""
    missing = []
    if auth_controller is None:
        missing.append(f"controllers/auth_controller.py missing: {_auth_import_error}")
    if list_controller is None:
        missing.append("controllers/list_controller.py missing")
    if item_controller is None:
        missing.append("controllers/item_controller.py missing")
    if render_auth_view is None:
        missing.append(f"views/auth_view.py missing: {_auth_view_error}")
    if render_dashboard_view is None:
        missing.append(f"views/dashboard_view.py missing: {_dashboard_view_error}")
    return missing

# ============================================================
# LOGOUT
# ============================================================

def _handle_logout():
    """Called from sidebar. Revokes DB session, clears state, reruns to login."""
    try:
        if auth_controller is not None:
            # Contract: logout() revokes token in DB
            auth_controller.logout()
    except Exception as e:
        print(f"[app] logout error: {e}")
    finally:
        # Always clear locally even if DB revoke fails
        st.session_state.clear()
        _init_session_state()
        st.rerun()

# ============================================================
# MAIN
# ============================================================

def main():
    st.set_page_config(
        page_title="To-Do List - The Problem Crushers",
        page_icon="✅",
        layout="wide",
        initial_sidebar_state="auto",
    )

    _init_session_state()

    # --- Dev health check: if a teammate hasn't pushed, show it clearly ---
    missing = _check_controllers()
    if missing and st.session_state.get("user") is None:
        # Only block if auth itself is missing - otherwise dashboard can still render
        if auth_controller is None or render_auth_view is None:
            st.title("✅ To-Do List")
            st.error("App is still being assembled. Missing modules:")
            for m in missing:
                st.code(m)
            st.info("Dumisani: Check that all feature branches are merged into dev.")
            st.stop()

    # --- Routing: Auth vs Dashboard ---
    user = _restore_session()

    if not user:
        # SIGNED OUT: Only auth view. No list data is loaded, no dashboard code runs.
        if render_auth_view is None:
            st.error("Auth view missing. Please contact Dumisani.")
            st.stop()
        try:
            render_auth_view()
        except Exception as e:
            st.error("Login screen failed to load. Please refresh.")
            print(f"[app] auth_view error: {e}\n{traceback.format_exc()}")
        st.stop()  # CRITICAL: prevents dashboard code running for signed-out users

    # --- LOGGED IN: Layout + Dashboard ---
    # Sidebar: user + logout + navigation. Dashboard view owns lists/items UI.
    # We put logout here (in app.py) so it works even if dashboard_view crashes.
    with st.sidebar:
        st.markdown(f"**👋 {user.get('name', 'User')}**")
        st.caption(user.get("email", ""))
        st.divider()

        # Global actions - always available
        if st.button("🚪 Log Out", use_container_width=True, key="app_logout"):
            _handle_logout()

        st.divider()
        st.caption("The Problem Crushers • Warm-Up")
        # Dev only: show controller health if something is missing
        if missing:
            with st.expander("⚠️ Dev: Missing Modules", expanded=False):
                for m in missing:
                    st.code(m)

    # --- Dashboard ---
    if render_dashboard_view is None:
        st.error("Dashboard view missing. Please contact CS Junior / Dumisani.")
        st.stop()

    try:
        # Contract: render_dashboard_view(user, controllers)
        # Pass controllers explicitly so dashboard_view doesn't need to import them
        # and Dumisani can mock them in tests.
        # Dashboard view signature must be: render_dashboard_view(user, list_controller, item_controller)
        # Fallback: if Junior wrote render_dashboard_view(user) only, try that.
        try:
            render_dashboard_view(user, list_controller, item_controller)
        except TypeError:
            # Old signature: render_dashboard_view(user)
            render_dashboard_view(user)

    except Exception as e:
        # Error boundary: never show stack trace to judges
        st.error("Something went wrong loading your lists. Please refresh the page.")
        st.caption("If this keeps happening, log out and log back in.")
        print(f"[app] dashboard error: {e}\n{traceback.format_exc()}")
        if st.button("Log Out (Fix Session)", key="app_error_logout"):
            _handle_logout()

if __name__ == "__main__":
    main()