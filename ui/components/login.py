"""Optional password for the screen, so a public link cannot spend the OpenAI key."""
import hmac
import os

import streamlit as st

import src.llm  # noqa: F401  importing it reads the .env file


def require_password() -> None:
    """Stop the page until the visitor types the password in APP_PASSWORD.
    Does nothing when APP_PASSWORD is not set, so running locally needs no login."""
    password = os.environ.get("APP_PASSWORD", "")
    if not password or st.session_state.get("logged_in"):
        return

    st.title("IT Ticket Analysis Assistant")
    with st.form("login_form"):
        typed = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted:
        if hmac.compare_digest(typed.encode(), password.encode()):  # safe comparison
            st.session_state["logged_in"] = True
            st.rerun()
        st.error("Wrong password.")
    st.stop()  # nothing below this line runs until the password is right
