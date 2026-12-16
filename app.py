"""CryptoLens — Understand, Track and Analyze Your Cryptocurrency Investments.

Full-stack Streamlit + Render PostgreSQL cryptocurrency analytics and portfolio platform.
"""

from __future__ import annotations

import streamlit as st

from src.auth import (
    AuthError,
    login_with_google_code,
    resolve_remember_session,
    revoke_remember_session,
)
from src.config import APP_NAME, APP_TAGLINE
from src.database import MarketRepository
from src.views.account_view import render_account_view
from src.views.auth_view import render_auth_view
from src.views.coin_detail_view import render_coin_detail_view
from src.views.coinbase_compare_view import render_coinbase_compare_view
from src.views.helpers import is_guest
from src.views.home_view import render_home_view
from src.views.market_view import render_market_view
from src.views.portfolio_view import render_portfolio_view

st.set_page_config(
    page_title=f"{APP_NAME} — {APP_TAGLINE}",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container {
        padding-top: 3.4rem;
        padding-bottom: 2.5rem;
        max-width: 1220px;
      }
      .obs-banner {
        display: flex;
        align-items: center;
        gap: 0.6rem;
        background: rgba(79, 70, 229, 0.08);
        border: 1px solid rgba(79, 70, 229, 0.28);
        border-radius: 10px;
        padding: 0.65rem 0.9rem;
        font-size: 0.86rem;
        line-height: 1.4;
        margin-bottom: 0.9rem;
      }
      .obs-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #4f46e5;
        flex-shrink: 0;
      }
      .source-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem 1.3rem;
        font-size: 0.83rem;
        padding: 0.55rem 0.85rem;
        border-radius: 10px;
        background: rgba(148, 163, 184, 0.10);
        border: 1px solid rgba(148, 163, 184, 0.22);
        margin-bottom: 0.95rem;
      }
      .cl-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.75rem;
      }
      .cl-kpi-card {
        border: 1px solid rgba(148, 163, 184, 0.25);
        background: rgba(148, 163, 184, 0.05);
        border-radius: 12px;
        padding: 0.85rem 0.95rem;
        height: 100%;
      }
      .cl-kpi-title {
        font-size: 0.8rem;
        font-weight: 600;
        opacity: 0.78;
        margin-bottom: 0.3rem;
      }
      .cl-kpi-value {
        font-size: 1.55rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        line-height: 1.15;
        margin-bottom: 0.4rem;
        word-break: break-word;
      }
      .cl-kpi-badge {
        display: inline-block;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 0.16rem 0.52rem;
        border-radius: 999px;
        margin-bottom: 0.32rem;
      }
      .cl-badge-pos {
        background: rgba(5, 150, 105, 0.14);
        color: #059669;
      }
      .cl-badge-neg {
        background: rgba(225, 29, 72, 0.14);
        color: #e11d48;
      }
      .cl-badge-neutral {
        background: rgba(100, 116, 139, 0.14);
        color: #475569;
      }
      .cl-kpi-sub {
        font-size: 0.76rem;
        opacity: 0.72;
      }
      .cl-cmp-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.85rem;
        margin-bottom: 0.75rem;
      }
      .cl-cmp-card {
        border: 1px solid rgba(148, 163, 184, 0.25);
        background: rgba(148, 163, 184, 0.05);
        border-radius: 12px;
        padding: 0.85rem 0.95rem;
      }
      .cl-cmp-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.5rem;
        margin-bottom: 0.55rem;
      }
      .cl-cmp-name {
        font-weight: 700;
        font-size: 0.96rem;
      }
      .cl-cmp-rows {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.45rem 0.75rem;
        font-size: 0.82rem;
      }
      .cl-cmp-rows div {
        display: flex;
        flex-direction: column;
      }
      .cl-cmp-rows span {
        opacity: 0.7;
        font-size: 0.74rem;
      }
      .cl-card-title {
        font-size: 1.04rem;
        font-weight: 700;
        margin: 0 0 0.18rem 0;
      }
      .cl-card-desc {
        font-size: 0.82rem;
        opacity: 0.75;
        margin: 0 0 0.4rem 0;
      }
      .cl-takeaway {
        background: rgba(79, 70, 229, 0.07);
        border-left: 3px solid #4f46e5;
        padding: 0.55rem 0.8rem;
        border-radius: 0 8px 8px 0;
        font-size: 0.85rem;
        margin: 0.5rem 0 0.75rem 0;
      }
      @media (max-width: 768px) {
        .block-container {
          padding-top: 3.1rem;
          padding-left: 0.85rem;
          padding-right: 0.85rem;
        }
        .cl-kpi-grid {
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 0.6rem;
        }
        .cl-kpi-value {
          font-size: 1.22rem;
        }
        .cl-cmp-grid {
          grid-template-columns: 1fr;
        }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_repository() -> MarketRepository:
    repo = MarketRepository()
    repo.init_schema()
    return repo


def _bootstrap_session(repo: MarketRepository) -> None:
    if "initialized" not in st.session_state:
        st.session_state["initialized"] = True
        st.session_state["user"] = None
        st.session_state["is_guest"] = False
        st.session_state["current_page"] = "Home"
        st.session_state["selected_coin_id"] = "bitcoin"
        st.session_state["show_auth_modal"] = False

    # Handle Google OAuth callback (?code=...)
    if "code" in st.query_params and st.session_state.get("user") is None:
        try:
            g_user = login_with_google_code(repo, str(st.query_params["code"]))
            st.session_state["user"] = g_user
            st.session_state["is_guest"] = False
            st.session_state["show_auth_modal"] = False
            del st.query_params["code"]
            if "state" in st.query_params:
                del st.query_params["state"]
            st.rerun()
        except AuthError as exc:
            st.error(f"Google sign-in failed: {exc}")

    # Restore Remember-Me session if present in URL query params
    if st.session_state.get("user") is None and "session" in st.query_params:
        restored = resolve_remember_session(repo, str(st.query_params["session"]))
        if restored:
            st.session_state["user"] = restored
            st.session_state["is_guest"] = False

    # Handle direct shared coin link (?coin=bitcoin)
    if "coin" in st.query_params:
        coin_param = str(st.query_params["coin"]).strip().lower()
        if coin_param:
            st.session_state["selected_coin_id"] = coin_param
            st.session_state["current_page"] = "Details"
            if st.session_state.get("user") is None:
                st.session_state["is_guest"] = True


def main() -> None:
    repo = get_repository()
    _bootstrap_session(repo)

    st.markdown(
        '<div class="obs-banner">'
        '<span class="obs-dot"></span>'
        "<span><strong>Market Observation & Portfolio Tracker:</strong> CryptoLens is for exploring "
        "market data and tracking personal holdings — not financial or investment advice.</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    user = st.session_state.get("user")
    guest = is_guest()

    # Show Login/Registration screen when user is neither logged in nor guest (or clicked Sign In)
    if (user is None and not guest) or st.session_state.get("show_auth_modal"):
        if st.session_state.get("show_auth_modal") and guest:
            if st.button("← Back to Guest View"):
                st.session_state["show_auth_modal"] = False
                st.rerun()
        render_auth_view(repo)
        return

    # Top Header + Auth Actions
    h_left, h_right = st.columns([3, 1.2])
    with h_left:
        st.markdown(f"## 🔍 {APP_NAME}")
        st.caption(f"{APP_TAGLINE} · Storage: {repo.backend_label}")
    with h_right:
        if guest:
            if st.button("Sign In / Register", type="primary", width="stretch", key="hdr_signin"):
                st.session_state["show_auth_modal"] = True
                st.rerun()
        else:
            if st.button(f"Logout (@{user['username']})", width="stretch", key="hdr_logout"):
                revoke_remember_session(repo, st.session_state.get("session_token"))
                st.session_state["user"] = None
                st.session_state["is_guest"] = False
                st.session_state.pop("session_token", None)
                if "session" in st.query_params:
                    del st.query_params["session"]
                st.rerun()

    # Mobile-friendly segmented top navigation
    nav_pages = [
        "Home",
        "Market",
        "Details",
        "Coinbase Compare",
        "Portfolio",
        "Account",
    ]
    current_page = st.session_state.get("current_page", "Home")
    if current_page not in nav_pages:
        current_page = "Home"

    picked_page = st.segmented_control(
        "Navigation",
        options=nav_pages,
        default=current_page,
        label_visibility="collapsed",
        key="top_nav_control",
    )
    if picked_page and picked_page != current_page:
        st.session_state["current_page"] = picked_page
        st.rerun()

    page = st.session_state.get("current_page", "Home")
    if page == "Home":
        render_home_view(repo)
    elif page == "Market":
        render_market_view(repo)
    elif page == "Details":
        render_coin_detail_view(repo)
    elif page == "Coinbase Compare":
        render_coinbase_compare_view(repo)
    elif page == "Portfolio":
        render_portfolio_view(repo)
    elif page == "Account":
        render_account_view(repo)


if __name__ == "__main__":
    main()
