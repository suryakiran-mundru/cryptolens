"""Login, Registration, Email Verification, Password Reset, Google OAuth, 2FA, and Guest view."""

from __future__ import annotations

import secrets
import streamlit as st

from src.auth import (
    AuthError,
    authenticate_user,
    build_google_auth_url,
    complete_password_reset,
    create_remember_session,
    google_oauth_configured,
    initiate_password_reset,
    register_user,
    resend_verification_code,
    validate_password_strength,
    verify_totp_code,
    verify_user_email,
)
from src.config import APP_NAME, APP_TAGLINE
from src.database import MarketRepository


def _complete_login(repo: MarketRepository, user: dict, remember: bool) -> None:
    st.session_state["user"] = user
    st.session_state["is_guest"] = False
    st.session_state["show_auth_modal"] = False
    st.session_state.pop("pending_2fa", None)

    if remember:
        token = create_remember_session(repo, user["user_id"])
        st.session_state["session_token"] = token
        st.query_params["session"] = token
    else:
        st.session_state.pop("session_token", None)
        if "session" in st.query_params:
            del st.query_params["session"]

    st.session_state["current_page"] = "Home"
    st.rerun()


def render_auth_view(repo: MarketRepository) -> None:
    st.markdown(
        f"""
        <div style="text-align:center;margin-bottom:1.2rem;">
          <h1 style="margin-bottom:0.2rem;">🔍 {APP_NAME}</h1>
          <p style="opacity:0.78;margin:0;">{APP_TAGLINE}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Handle pending 2FA step first if triggered
    pending = st.session_state.get("pending_2fa")
    if pending:
        with st.container(border=True):
            st.subheader("Two-Factor Authentication (2FA)")
            st.write(
                f"Enter the 6-digit code from your authenticator app for **{pending['user']['email']}**."
            )
            totp_code = st.text_input("6-Digit Authenticator Code", max_chars=8, key="login_2fa_code")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Verify & Sign In", type="primary", width="stretch"):
                    if verify_totp_code(pending["totp_secret"], totp_code):
                        _complete_login(repo, pending["user"], pending["remember"])
                    else:
                        st.error("Invalid 2FA code. Please try again.")
            with c2:
                if st.button("Cancel", width="stretch"):
                    st.session_state.pop("pending_2fa", None)
                    st.rerun()
        return

    _, center_col, _ = st.columns([1, 2.2, 1])
    with center_col:
        tab_login, tab_register, tab_recover = st.tabs(
            ["Sign In", "Create Account", "Verify / Reset Password"]
        )

        # --- LOGIN TAB ---
        with tab_login:
            with st.container(border=True):
                show_pw = st.checkbox("Show password", key="login_show_pw")
                pw_type = "default" if show_pw else "password"

                email_or_user = st.text_input(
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

                if st.button("Sign In", type="primary", width="stretch", key="btn_login"):
                    try:
                        res = authenticate_user(repo, email_or_user, password)
                        if res["requires_2fa"]:
                            st.session_state["pending_2fa"] = {
                                "user": res["user"],
                                "totp_secret": res["totp_secret"],
                                "remember": remember,
                            }
                            st.rerun()
                        else:
                            _complete_login(repo, res["user"], remember)
                    except AuthError as exc:
                        st.error(str(exc))

                st.divider()
                g_col, guest_col = st.columns(2)
                with g_col:
                    if google_oauth_configured():
                        state_tok = secrets.token_urlsafe(16)
                        st.session_state["oauth_state"] = state_tok
                        auth_url = build_google_auth_url(state_tok)
                        st.link_button("Continue with Google", auth_url, width="stretch")
                    else:
                        if st.button(
                            "Continue with Google",
                            width="stretch",
                            help="Requires GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI in Secrets.",
                        ):
                            st.info(
                                "Google OAuth activates automatically once `GOOGLE_CLIENT_ID`, "
                                "`GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` are added to Secrets."
                            )
                with guest_col:
                    if st.button("Continue as Guest", width="stretch", key="btn_guest"):
                        st.session_state["user"] = None
                        st.session_state["is_guest"] = True
                        st.session_state["show_auth_modal"] = False
                        st.session_state["current_page"] = "Home"
                        st.rerun()

                st.caption(
                    "Guest users can explore live market data and Coinbase analytics, "
                    "while registered accounts can save portfolios, watchlists, alerts, and reports."
                )

        # --- REGISTER TAB ---
        with tab_register:
            with st.container(border=True):
                show_reg_pw = st.checkbox("Show passwords", key="reg_show_pw")
                reg_type = "default" if show_reg_pw else "password"

                full_name = st.text_input("Full Name", placeholder="Surya Kiran", key="reg_name")
                username = st.text_input("Username", placeholder="surya_kiran", key="reg_user")
                email = st.text_input("Email ID", placeholder="you@example.com", key="reg_email")
                pw1 = st.text_input("Password", type=reg_type, key="reg_pw1")
                pw2 = st.text_input("Confirm Password", type=reg_type, key="reg_pw2")

                if pw1:
                    missing = validate_password_strength(pw1)
                    if missing:
                        st.caption("Password needs: " + ", ".join(missing))
                    else:
                        st.caption("✅ Strong password")

                if st.button("Create Account", type="primary", width="stretch", key="btn_register"):
                    try:
                        res = register_user(repo, username, full_name, email, pw1, pw2)
                        st.success(
                            f"Account created for **{res['user']['username']}**! "
                            f"User ID: `{res['user']['user_id']}`"
                        )
                        if res["emailed"]:
                            st.info("A 6-digit verification code has been sent to your email.")
                        else:
                            st.warning(
                                f"SMTP email is not configured on this server. "
                                f"Use this verification code in the **Verify / Reset Password** tab: "
                                f"**`{res['dev_verification_code']}`**"
                            )
                    except AuthError as exc:
                        st.error(str(exc))

        # --- VERIFY & RESET TAB ---
        with tab_recover:
            with st.container(border=True):
                st.markdown("**Email Verification**")
                ver_email = st.text_input("Account Email", key="ver_email")
                ver_code = st.text_input("6-Digit Verification Code", key="ver_code")
                vc1, vc2 = st.columns(2)
                with vc1:
                    if st.button("Verify Email", width="stretch"):
                        try:
                            verify_user_email(repo, ver_email, ver_code)
                            st.success("Email verified! You can now sign in.")
                        except AuthError as exc:
                            st.error(str(exc))
                with vc2:
                    if st.button("Resend Code", width="stretch"):
                        try:
                            out = resend_verification_code(repo, ver_email)
                            if out["emailed"]:
                                st.info("Verification code emailed.")
                            else:
                                st.info(f"Verification code: **`{out['dev_verification_code']}`**")
                        except AuthError as exc:
                            st.error(str(exc))

                st.divider()
                st.markdown("**Forgot / Reset Password**")
                rst_email = st.text_input("Registered Email", key="rst_email")
                if st.button("Send Password Reset Code", width="stretch"):
                    try:
                        out = initiate_password_reset(repo, rst_email)
                        if out["emailed"]:
                            st.info("Password reset code sent to your email.")
                        else:
                            st.warning(
                                f"SMTP email is not configured. Reset code: **`{out['dev_reset_code']}`**"
                            )
                    except AuthError as exc:
                        st.error(str(exc))

                rst_code = st.text_input("Reset Code", key="rst_code")
                new_pw1 = st.text_input("New Password", type="password", key="rst_pw1")
                new_pw2 = st.text_input("Confirm New Password", type="password", key="rst_pw2")
                if st.button("Reset Password", type="primary", width="stretch"):
                    try:
                        complete_password_reset(repo, rst_email, rst_code, new_pw1, new_pw2)
                        st.success("Password updated! Sign in with your new password.")
                    except AuthError as exc:
                        st.error(str(exc))
