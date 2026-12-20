"""CryptoLens — Understand Cryptocurrency Market Behavior."""

from __future__ import annotations

import html
import streamlit as st

from src.analytics import format_money
from src.auth import resolve_remember_session, revoke_remember_session
from src.config import (
    APP_NAME,
    APP_TAGLINE,
    COINS_BY_ID,
    DEFAULT_PERIOD,
    NAV_SECTIONS,
    SUPPORTED_CURRENCIES,
)
from src.database import DatabaseError, get_repository
from src.ui_charts import render_coin_logo_html, render_pct_pill_html
from src.views.auth_view import render_login_page
from src.views.coin_comparison import render_coin_comparison
from src.views.helpers import (
    get_active_currency,
    get_cached_wishlist,
    load_live_market_snapshot,
    sync_coin_selection,
)
from src.views.market_overview import render_market_overview
from src.views.price_analysis import render_price_analysis
from src.views.volatility_analysis import render_volatility_analysis
from src.views.volume_analysis import render_volume_analysis

st.set_page_config(
    page_title=f"{APP_NAME} — {APP_TAGLINE}",
    page_icon="◐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean Light Fintech Design System matching reference UI
st.markdown(
    """
    <style>
      :root {
        --bg-page: #FFFFFF;
        --bg-sidebar: #F8FAFC;
        --border-subtle: #E2E8F0;
        --text-main: #0F172A;
        --text-muted: #64748B;
        --accent-blue: #2563EB;
        --green: #10B981;
        --red: #EF4444;
      }

      .stApp {
        background-color: var(--bg-page);
        color: var(--text-main);
      }

      section[data-testid="stSidebar"] {
        background-color: var(--bg-sidebar);
        border-right: 1px solid var(--border-subtle);
      }
      section[data-testid="stSidebar"] .block-container {
        padding-top: 1.1rem;
      }

      .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1200px;
      }

      /* Sidebar Brand */
      .cl-side-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 1.1rem;
      }
      .cl-brand-icon {
        width: 34px;
        height: 34px;
        border-radius: 10px;
        background: linear-gradient(135deg, #2563EB, #4F46E5);
        color: #FFFFFF;
        display: grid;
        place-items: center;
        font-weight: 800;
        font-size: 1rem;
        flex-shrink: 0;
        box-shadow: 0 3px 10px rgba(37, 99, 235, 0.25);
      }
      .cl-brand-name {
        font-size: 1.15rem;
        font-weight: 800;
        color: var(--text-main);
        letter-spacing: -0.02em;
      }
      .cl-side-label {
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #94A3B8;
        margin: 0.9rem 0 0.45rem 0;
        text-transform: uppercase;
      }

      /* Sidebar Watchlist Items */
      .cl-side-wl-row {
        display: flex;
        align-items: center;
        gap: 9px;
        padding: 7px 6px;
        border-radius: 8px;
        margin-bottom: 4px;
      }
      .cl-side-wl-row:hover {
        background-color: #EFF6FF;
      }
      .cl-side-wl-name {
        font-size: 0.82rem;
        font-weight: 600;
        color: #334155;
        line-height: 1.2;
      }
      .cl-side-wl-price {
        font-size: 0.84rem;
        font-weight: 800;
        color: var(--text-main);
        display: inline-flex;
        align-items: center;
        gap: 6px;
        margin-top: 2px;
      }

      /* Page Headings */
      .cl-page-head {
        font-size: 1.38rem;
        font-weight: 700;
        color: var(--text-main);
        display: flex;
        align-items: center;
        gap: 8px;
        margin: 0.4rem 0 0.9rem 0;
      }
      .cl-page-chevron {
        color: #64748B;
        font-weight: 500;
      }
      .cl-sec-title {
        margin: 0.15rem 0 0.1rem 0;
        font-size: 1.32rem;
        font-weight: 700;
        color: var(--text-main);
      }
      .cl-sec-question {
        margin: 0 0 0.75rem 0;
        font-size: 0.9rem;
        color: var(--accent-blue);
        font-weight: 500;
      }

      /* Soft Percentage Pills (matching reference screenshot) */
      .cl-pill {
        display: inline-flex;
        align-items: center;
        gap: 3px;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 0.76rem;
        font-weight: 700;
        white-space: nowrap;
      }
      .cl-pill-pos {
        background-color: #ECFDF5;
        color: #059669;
      }
      .cl-pill-neg {
        background-color: #FEF2F2;
        color: #DC2626;
      }
      .cl-pill-neutral {
        background-color: #EFF6FF;
        color: #2563EB;
      }

      /* Top 3 Featured Coin Cards */
      .cl-feat-card-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.45rem;
      }
      .cl-feat-title {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 0.9rem;
        font-weight: 600;
        color: var(--text-main);
      }
      .cl-feat-price-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 0.25rem;
      }
      .cl-feat-price {
        font-size: 1.65rem;
        font-weight: 800;
        color: var(--text-main);
        letter-spacing: -0.02em;
      }
      .cl-feat-sub {
        font-size: 0.8rem;
        color: var(--text-muted);
        margin-bottom: 0.45rem;
      }

      /* Market Table Layout */
      .cl-tbl-head {
        display: grid;
        grid-template-columns: 0.45fr 2.2fr 1.25fr 1fr 1fr 1fr;
        align-items: center;
        padding: 0.55rem 0.4rem;
        border-top: 1px solid var(--border-subtle);
        border-bottom: 1px solid var(--border-subtle);
        font-size: 0.78rem;
        font-weight: 600;
        color: var(--text-muted);
        margin-top: 0.45rem;
      }
      .cl-tbl-row {
        display: grid;
        grid-template-columns: 0.45fr 2.2fr 1.25fr 1fr 1fr 1fr;
        align-items: center;
        padding: 0.72rem 0.4rem;
        border-bottom: 1px solid #F1F5F9;
        font-size: 0.88rem;
        color: var(--text-main);
      }
      .cl-tbl-asset {
        display: flex;
        align-items: center;
        gap: 10px;
        font-weight: 600;
        min-width: 0;
      }
      .cl-tbl-sym {
        color: var(--text-muted);
        font-weight: 500;
      }
      .cl-tbl-price {
        font-weight: 700;
        color: var(--text-main);
      }

      /* Analytics Sections (Price, Volatility, Volume, Comparison) */
      .cl-source-strip {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.45rem 1.2rem;
        background-color: #F8FAFC;
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 0.52rem 0.85rem;
        font-size: 0.81rem;
        color: var(--text-muted);
        margin-bottom: 0.95rem;
      }
      .cl-source-strip strong {
        color: var(--text-main);
      }
      .cl-status-pill {
        display: inline-block;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 700;
      }
      .cl-status-live {
        background-color: #ECFDF5;
        color: #059669;
      }
      .cl-status-stale {
        background-color: #FEF3C7;
        color: #B45309;
      }
      .cl-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.8rem;
      }
      .cl-kpi-card {
        background-color: #FFFFFF;
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 0.9rem 1rem;
        height: 100%;
      }
      .cl-kpi-title {
        font-size: 0.79rem;
        font-weight: 600;
        color: var(--text-muted);
        margin-bottom: 0.35rem;
      }
      .cl-kpi-value {
        font-size: 1.42rem;
        font-weight: 800;
        color: var(--text-main);
        letter-spacing: -0.02em;
        line-height: 1.15;
        margin-bottom: 0.4rem;
        word-break: break-word;
      }
      .cl-kpi-sub {
        font-size: 0.76rem;
        color: var(--text-muted);
        line-height: 1.35;
        margin-top: 0.3rem;
      }
      .cl-callout {
        background-color: #F8FAFC;
        border: 1px solid var(--border-subtle);
        border-left: 3px solid var(--accent-blue);
        border-radius: 10px;
        padding: 0.75rem 1rem;
        font-size: 0.87rem;
        color: var(--text-main);
        line-height: 1.5;
        margin: 0.85rem 0;
      }
      .cl-muted {
        color: var(--text-muted);
        font-size: 0.81rem;
      }
      .cl-card-title {
        font-size: 1.02rem;
        font-weight: 700;
        color: var(--text-main);
        margin: 0 0 0.16rem 0;
      }
      .cl-card-desc {
        font-size: 0.82rem;
        color: var(--text-muted);
        margin: 0 0 0.35rem 0;
      }
      .cl-cmp-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.85rem;
      }
      .cl-cmp-card {
        background-color: #FFFFFF;
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 0.9rem 1rem;
      }
      .cl-cmp-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.5rem;
        margin-bottom: 0.6rem;
      }
      .cl-cmp-name {
        font-weight: 700;
        font-size: 0.95rem;
        color: var(--text-main);
      }
      .cl-cmp-rows {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.5rem 0.75rem;
        font-size: 0.85rem;
        color: var(--text-main);
      }
      .cl-cmp-rows div {
        display: flex;
        flex-direction: column;
      }
      .cl-cmp-rows span {
        color: var(--text-muted);
        font-size: 0.74rem;
      }
      div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF;
        border-color: var(--border-subtle) !important;
        border-radius: 14px;
      }

      @media (max-width: 768px) {
        .block-container {
          padding-top: 1.2rem;
          padding-left: 0.85rem;
          padding-right: 0.85rem;
        }
        .cl-kpi-grid {
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 0.6rem;
        }
        .cl-kpi-value {
          font-size: 1.18rem;
        }
        .cl-cmp-grid {
          grid-template-columns: 1fr;
        }
        .cl-tbl-head,
        .cl-tbl-row {
          grid-template-columns: 0.4fr 1.8fr 1.1fr 0.9fr;
        }
        .cl-hide-mobile {
          display: none !important;
        }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_state() -> None:
    if "initialized" not in st.session_state:
        st.session_state["initialized"] = True
        st.session_state["user"] = None
        st.session_state["is_guest"] = False
        st.session_state["show_login_page"] = False
        st.session_state["active_section"] = NAV_SECTIONS[0]
        st.session_state["selected_coin_id"] = "bitcoin"
        st.session_state["selected_period_days"] = DEFAULT_PERIOD
        st.session_state["currency_code"] = "USD"

    if st.session_state.get("user") is None and "session" in st.query_params:
        try:
            repo = get_repository()
            restored = resolve_remember_session(repo, str(st.query_params["session"]))
            if restored:
                st.session_state["user"] = restored
                st.session_state["is_guest"] = False
        except DatabaseError:
            pass

    if "_nav_target" in st.session_state:
        target = st.session_state.pop("_nav_target")
        if target in NAV_SECTIONS:
            st.session_state["active_section"] = target


def _render_sidebar(user: dict | None) -> None:
    nav_icons = {
        "Market Overview": "🛒",
        "Price Analysis": "📈",
        "Volatility Analysis": "〰",
        "Volume Analysis": "📊",
        "Coin Comparison": "⚖️",
    }

    with st.sidebar:
        st.markdown(
            f"""
            <div class="cl-side-brand">
              <div class="cl-brand-icon">◐</div>
              <span class="cl-brand-name">{APP_NAME}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="cl-side-label">GENERAL</div>', unsafe_allow_html=True)
        current_section = st.session_state.get("active_section", NAV_SECTIONS[0])
        for sec in NAV_SECTIONS:
            is_active = sec == current_section
            btn_type = "primary" if is_active else "secondary"
            if st.button(
                f"{nav_icons.get(sec, '•')}  {sec}",
                key=f"side_nav_{sec}",
                type=btn_type,
                width="stretch",
            ):
                st.session_state["active_section"] = sec
                st.rerun()

        # Sidebar WATCHLIST section matching reference screenshot
        st.markdown('<div class="cl-side-label">WATCHLIST ⌄</div>', unsafe_allow_html=True)
        wishlist = get_cached_wishlist()
        currency = get_active_currency()
        wl_ids = tuple(item["coin_id"] for item in wishlist)
        snapshot = load_live_market_snapshot(extra_ids=wl_ids)
        by_id = (snapshot or {}).get("by_id", {})

        if not wishlist:
            st.caption("Click ☆ on any coin to pin it to your Watchlist.")
        else:
            for item in wishlist[:6]:
                live_c = by_id.get(item["coin_id"], {})
                logo = live_c.get("image") or COINS_BY_ID.get(item["coin_id"], {}).get("logo", "")
                price_txt = format_money(
                    live_c.get("current_price"),
                    symbol=currency["symbol"],
                    rate=currency["rate"],
                )
                chg_html = render_pct_pill_html(live_c.get("price_change_percentage_24h"))
                logo_html = render_coin_logo_html(logo, item["coin_symbol"], item["coin_name"], size=24)

                c_info, c_open = st.columns([4.2, 1])
                with c_info:
                    st.markdown(
                        f'<div class="cl-side-wl-row">{logo_html}'
                        f'<div><div class="cl-side-wl-name">{html.escape(item["coin_name"])} ({html.escape(item["coin_symbol"])})</div>'
                        f'<div class="cl-side-wl-price">{html.escape(price_txt)} {chg_html}</div></div></div>',
                        unsafe_allow_html=True,
                    )
                with c_open:
                    if st.button("↗", key=f"side_wl_open_{item['coin_id']}", help=f"Analyze {item['coin_symbol']}"):
                        sync_coin_selection(item["coin_id"])
                        st.session_state["active_section"] = "Price Analysis"
                        st.rerun()

        st.divider()
        currency_codes = list(SUPPORTED_CURRENCIES.keys())
        st.selectbox(
            "Display Currency",
            options=currency_codes,
            format_func=lambda code: f"{code} ({SUPPORTED_CURRENCIES[code][1].strip()})",
            key="currency_code",
        )

        if user:
            st.caption(f"Signed in as **@{user['username']}**")
            if st.button("Logout", width="stretch", key="global_logout_btn"):
                try:
                    revoke_remember_session(get_repository(), st.session_state.get("session_token"))
                except DatabaseError:
                    pass
                st.session_state["user"] = None
                st.session_state["is_guest"] = False
                st.session_state["show_login_page"] = False
                st.session_state.pop("session_token", None)
                st.session_state.pop("wishlist_client_id", None)
                st.session_state.pop("wishlist_cache", None)
                if "session" in st.query_params:
                    del st.query_params["session"]
                st.rerun()
        else:
            st.caption("Browsing in **Guest Mode**")
            if st.button("Sign In / Create Account", type="primary", width="stretch", key="global_signin_btn"):
                st.session_state["show_login_page"] = True
                st.rerun()


def main() -> None:
    _init_state()

    user = st.session_state.get("user")
    is_guest = bool(st.session_state.get("is_guest", False))

    if (user is None and not is_guest) or st.session_state.get("show_login_page"):
        if st.session_state.get("show_login_page") and is_guest:
            if st.button("← Back to Dashboard", key="back_to_dash_btn"):
                st.session_state["show_login_page"] = False
                st.rerun()
        render_login_page()
        return

    _render_sidebar(user)

    section = st.session_state["active_section"]
    if section == "Market Overview":
        render_market_overview()
    elif section == "Price Analysis":
        render_price_analysis()
    elif section == "Volatility Analysis":
        render_volatility_analysis()
    elif section == "Volume Analysis":
        render_volume_analysis()
    elif section == "Coin Comparison":
        render_coin_comparison()


if __name__ == "__main__":
    main()
