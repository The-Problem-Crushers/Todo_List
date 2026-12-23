import streamlit as st
from controllers import auth_controller
from views.components import error_box, success_box

def render_auth_view():
    st.set_page_config(page_title="To-Do List - Login", layout="centered")

    # --- Header ---
    st.title("✅ To-Do List")
    st.caption("The Problem Crushers • Organise your work, tick it off.")
    st.divider()

    # --- Toggle: Login / Signup ---
    # Use session_state so toggle survives reruns
    if "auth_mode" not in st.session_state:
        st.session_state.auth_mode = "Login"

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Login", use_container_width=True, type="primary" if st.session_state.auth_mode == "Login" else "secondary"):
            st.session_state.auth_mode = "Login"
            st.rerun()
    with col2:
        if st.button("Sign Up", use_container_width=True, type="primary" if st.session_state.auth_mode == "Sign Up" else "secondary"):
            st.session_state.auth_mode = "Sign Up"
            st.rerun()

    st.write("")  # spacer

    if st.session_state.auth_mode == "Login":
        _render_login()
    else:
        _render_signup()

    # --- Footer help ---
    st.divider()
    st.caption("Test account for judges: judge@problemcrushers.com / Judge1234!")
    st.caption("Your lists are private. No one else can see them.")

def _render_login():
    st.subheader("Welcome back")
    st.caption("Log in to see your lists.")

    # Use a form so Enter key submits, and inputs clear on error correctly
    with st.form("login_form", clear_on_submit=False):
        email = st.text_input("Email", placeholder="you@example.com", key="login_email")
        password = st.text_input("Password", type="password", placeholder="Your password", key="login_password")
        submitted = st.form_submit_button("Log In", use_container_width=True, type="primary")

    if submitted:
        # --- Validation in VIEW (quick checks, before controller) ---
        if not email.strip() or not password:
            error_box("All fields required. Please enter email and password.")
            return
        if "@" not in email or "." not in email:
            error_box("Please enter a valid email address.")
            return

        # --- Call CONTROLLER (EE's code does bcrypt + session) ---
        ok, result = auth_controller.login(email.strip(), password)

        if ok:
            # result = user dict
            st.session_state.user = result
            success_box(f"Welcome back, {result.get('name', 'there')}!")
            st.rerun()  # app.py will now route to dashboard_view
        else:
            # result = error string, e.g. "Invalid email or password"
            error_box(result)

def _render_signup():
    st.subheader("Create your account")
    st.caption("One account, your lists on any device.")

    with st.form("signup_form", clear_on_submit=False):
        name = st.text_input("Display Name", placeholder="e.g. Dumisani", key="signup_name")
        email = st.text_input("Email", placeholder="you@example.com", key="signup_email")
        password = st.text_input("Password", type="password", placeholder="At least 6 characters", key="signup_password")
        password2 = st.text_input("Confirm Password", type="password", placeholder="Repeat password", key="signup_password2")
        submitted = st.form_submit_button("Create Account", use_container_width=True, type="primary")

    if submitted:
        # --- Validation in VIEW ---
        if not name.strip() or not email.strip() or not password or not password2:
            error_box("All fields required. Please fill in name, email, and password.")
            return
        if "@" not in email or "." not in email:
            error_box("Please enter a valid email address.")
            return
        if len(password) < 8:
            error_box("Password must be at least 8 characters.")
            return
        if password != password2:
            error_box("Passwords do not match. Please try again.")
            return

        # --- Call CONTROLLER ---
        ok, result = auth_controller.signup(email,name,password)

        if ok:
            st.session_state.user = result
            success_box("Account created! Taking you to your lists...")
            st.rerun()
        else:
            # e.g. "Account already exists"
            error_box(result)

def render_logout_button():
    # Call this from dashboard sidebar - keeps logout in one place
    if st.button("Log Out", use_container_width=True):
        auth_controller.logout()
        st.session_state.clear()
        st.rerun()