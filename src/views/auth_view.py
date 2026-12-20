"""Clean light-fintech Login, Registration, and Guest access view for CryptoLens."""

from __future__ import annotations

import streamlit as st

from src.auth import (
    AuthError,
    authenticate_user,
    create_remember_session,
    register_user,
    validate_password_strength,
)
from src.config import APP_NAME, APP_TAGLINE
from src.database import DatabaseError, get_repository


def _complete_login(user: dict, remember: bool) -> None:
    st.session_state["user"] = user
    st.session_state["is_guest"] = False
    st.session_state["show_login_page"] = False
    st.session_state.pop("wishlist_client_id", None)
    st.session_state.pop("wishlist_cache", None)

    if remember:
        try:
            repo = get_repository()
            token = create_remember_session(repo, user["user_id"])
            st.session_state["session_token"] = token
            st.query_params["session"] = token
        except DatabaseError:
            pass
    else:
        st.session_state.pop("session_token", None)
        if "session" in st.query_params:
            del st.query_params["session"]

    st.rerun()


def render_login_page() -> None:
    """Render centered light-fintech Sign In / Create Account / Guest card."""
    _, center, _ = st.columns([1, 1.75, 1])
    with center:
        st.markdown(
            f"""
            <div style="text-align:center;margin-bottom:1.1rem;">
              <div class="cl-brand-icon" style="margin:0 auto 0.6rem auto;width:48px;height:48px;font-size:1.25rem;border-radius:14px;">◐</div>
              <h1 style="margin:0;font-size:1.85rem;font-weight:800;color:#0F172A;letter-spacing:-0.02em;">{APP_NAME}</h1>
              <p style="margin:0.2rem 0 0 0;font-size:0.9rem;color:#64748B;">{APP_TAGLINE}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_signin, tab_signup = st.tabs(["Sign In", "Create Account"])

        with tab_signin:
            with st.container(border=True):
                show_pw = st.checkbox("Show password", key="login_show_pw")
                pw_type = "default" if show_pw else "password"

                ident = st.text_input(
                    "Email or Username",
                    placeholder="you@example.com",
                    key="login_ident",
                )
                password = st.text_input(
                    "Password",
                    type=pw_type,
                    placeholder="Enter your password",
                    key="login_pw",
                )
                remember = st.checkbox("Remember me for 14 days", value=True, key="login_remember")

                if st.button("Sign In", type="primary", width="stretch", key="btn_signin"):
                    try:
                        repo = get_repository()
                        user = authenticate_user(repo, ident, password)
                        _complete_login(user, remember)
                    except (AuthError, DatabaseError) as exc:
                        st.error(str(exc))

                st.divider()
                if st.button("Continue as Guest", width="stretch", key="btn_continue_guest"):
                    st.session_state["user"] = None
                    st.session_state["is_guest"] = True
                    st.session_state["show_login_page"] = False
                    st.session_state.pop("wishlist_client_id", None)
                    st.session_state.pop("wishlist_cache", None)
                    st.rerun()

                st.caption(
                    "Sign in to sync your Watchlist across sessions, or continue as a Guest to explore live market data."
                )

        with tab_signup:
            with st.container(border=True):
                show_reg_pw = st.checkbox("Show passwords", key="reg_show_pw")
                reg_type = "default" if show_reg_pw else "password"

                full_name = st.text_input("Full Name", placeholder="Surya Kiran", key="reg_full_name")
                username = st.text_input("Username", placeholder="surya_kiran", key="reg_username")
                email = st.text_input("Email Address", placeholder="you@example.com", key="reg_email")
                pw1 = st.text_input("Password", type=reg_type, key="reg_pw1")
                pw2 = st.text_input("Confirm Password", type=reg_type, key="reg_pw2")

                if pw1:
                    unmet = validate_password_strength(pw1)
                    if unmet:
                        st.caption("Password needs: " + ", ".join(unmet))
                    else:
                        st.caption("✅ Password strength looks good")

                if st.button("Create Account & Sign In", type="primary", width="stretch", key="btn_signup"):
                    try:
                        repo = get_repository()
                        user = register_user(repo, username, full_name, email, pw1, pw2)
                        _complete_login(user, remember=True)
                    except (AuthError, DatabaseError) as exc:
                        st.error(str(exc))
