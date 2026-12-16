"""Account Profile, Email Verification, TOTP 2FA Setup, and Admin Management Panel."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth import (
    AuthError,
    disable_totp,
    enable_totp,
    generate_totp_qr_bytes,
    get_system_stats,
    get_user_by_id,
    list_all_users,
    resend_verification_code,
    set_user_verified,
    setup_totp_secret,
    update_user_role,
    verify_user_email,
)
from src.database import MarketRepository
from src.views.helpers import require_registered_banner


def render_account_view(repo: MarketRepository) -> None:
    st.markdown("### 👤 Account, Security & Admin")
    if not require_registered_banner("account security, 2FA, and admin tools"):
        return

    user = get_user_by_id(repo, st.session_state["user"]["user_id"]) or st.session_state["user"]
    st.session_state["user"] = user

    # Profile Card
    with st.container(border=True):
        st.markdown('<p class="cl-card-title">User Profile</p>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.write(f"**Full Name:** {user['full_name']}")
        c1.write(f"**Username:** @{user['username']}")
        c1.write(f"**Email:** {user['email']}")
        c2.write(f"**User ID:** `{user['user_id']}`")
        c2.write(f"**Role:** `{user['role']}` · **Provider:** `{user['auth_provider']}`")
        c2.write(
            f"**Verified:** {'✅ Yes' if user['is_verified'] else '⚠️ Pending'} · "
            f"**Created:** {user['created_at']}"
        )

    # Email Verification if not yet verified
    if not user["is_verified"]:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">Verify Your Email</p>', unsafe_allow_html=True)
            vcode = st.text_input("Enter 6-digit verification code", key="acc_ver_code")
            b1, b2 = st.columns(2)
            if b1.button("Verify Email", type="primary", width="stretch", key="acc_ver_btn"):
                try:
                    verify_user_email(repo, user["email"], vcode)
                    st.session_state["user"] = get_user_by_id(repo, user["user_id"])
                    st.success("Email verified!")
                    st.rerun()
                except AuthError as exc:
                    st.error(str(exc))
            if b2.button("Resend Code", width="stretch", key="acc_resend_btn"):
                try:
                    out = resend_verification_code(repo, user["email"])
                    if out["emailed"]:
                        st.info("Verification code sent to your email.")
                    else:
                        st.warning(f"SMTP not configured — use code: **`{out['dev_verification_code']}`**")
                except AuthError as exc:
                    st.error(str(exc))

    # Two-Factor Authentication (TOTP)
    with st.container(border=True):
        st.markdown('<p class="cl-card-title">🔐 Two-Factor Authentication (TOTP 2FA)</p>', unsafe_allow_html=True)
        if user["two_factor_enabled"]:
            st.success("Two-factor authentication is **ENABLED** on your account.")
            if st.button("Disable 2FA", key="btn_disable_2fa"):
                disable_totp(repo, user["user_id"])
                st.session_state["user"] = get_user_by_id(repo, user["user_id"])
                st.info("2FA disabled.")
                st.rerun()
        else:
            st.write("Protect your account with Google Authenticator, Authy, or any TOTP app.")
            if st.button("Generate 2FA Setup QR Code", key="btn_gen_2fa"):
                st.session_state["totp_setup"] = setup_totp_secret(repo, user["user_id"], user["email"])

            setup = st.session_state.get("totp_setup")
            if setup:
                qr_col, form_col = st.columns([1, 1.5])
                with qr_col:
                    st.image(generate_totp_qr_bytes(setup["uri"]), width=190)
                with form_col:
                    st.caption(f"Manual setup key: `{setup['secret']}`")
                    totp_confirm = st.text_input("Enter 6-digit code from app", key="acc_2fa_confirm")
                    if st.button("Confirm & Enable 2FA", type="primary", key="btn_enable_2fa"):
                        try:
                            enable_totp(repo, user["user_id"], totp_confirm)
                            st.session_state.pop("totp_setup", None)
                            st.session_state["user"] = get_user_by_id(repo, user["user_id"])
                            st.success("2FA is now active!")
                            st.rerun()
                        except AuthError as exc:
                            st.error(str(exc))

    # Admin Panel (strictly role-based access!)
    if user["role"] == "admin":
        st.divider()
        st.markdown("### 🛡️ Admin Management Panel")
        stats = get_system_stats(repo)
        a1, a2, a3, a4, a5 = st.columns(5)
        a1.metric("Users", stats["users"])
        a2.metric("Portfolios", stats["portfolios"])
        a3.metric("Holdings", stats["holdings"])
        a4.metric("Alerts", stats["alerts"])
        a5.metric("Coinbase Candles", stats["coinbase_candles"])

        all_users = list_all_users(repo)
        st.dataframe(pd.DataFrame(all_users), width="stretch", hide_index=True)

        with st.container(border=True):
            st.markdown('<p class="cl-card-title">Manage User Roles & Verification</p>', unsafe_allow_html=True)
            user_map = {u["user_id"]: f"{u['username']} ({u['email']}) — {u['role']}" for u in all_users}
            target_uid = st.selectbox("Select User", list(user_map.keys()), format_func=lambda k: user_map[k], key="adm_uid")
            mc1, mc2, mc3 = st.columns(3)
            new_role = mc1.selectbox("Role", ["user", "admin"], key="adm_role")
            if mc2.button("Update Role", width="stretch", key="adm_set_role"):
                update_user_role(repo, target_uid, new_role)
                st.success("Role updated.")
                st.rerun()
            if mc3.button("Toggle Verified", width="stretch", key="adm_tog_ver"):
                current_u = next(u for u in all_users if u["user_id"] == target_uid)
                set_user_verified(repo, target_uid, not current_u["is_verified"])
                st.success("Verification status updated.")
                st.rerun()

        if st.button("Force Sync All Coinbase Exchange Data", key="adm_sync_cb"):
            with st.spinner("Syncing Coinbase Exchange..."):
                res, warns = repo.sync_all_coins(force=True)
            st.success(f"Synced Coinbase candles: { {k: v['rows_upserted'] for k, v in res.items()} }")
            for w in warns:
                st.warning(w)
