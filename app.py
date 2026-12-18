"""CryptoLens — Understand Cryptocurrency Market Behavior."""

from __future__ import annotations

import streamlit as st

from src.config import APP_NAME, APP_TAGLINE, DEFAULT_PERIOD, NAV_SECTIONS
from src.market_api import fetch_coin_history, fetch_market_overview
from src.views.coin_comparison import render_coin_comparison
from src.views.market_overview import render_market_overview
from src.views.price_analysis import render_price_analysis
from src.views.volatility_analysis import render_volatility_analysis
from src.views.volume_analysis import render_volume_analysis

st.set_page_config(
    page_title=f"{APP_NAME} — {APP_TAGLINE}",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Professional Dark Fintech Design System
st.markdown(
    """
    <style>
      :root {
        --bg-navy: #070B14;
        --bg-charcoal: #0F172A;
        --bg-card: #111827;
        --border-subtle: rgba(148, 163, 184, 0.16);
        --text-white: #F8FAFC;
        --text-muted: #94A3B8;
        --accent-cyan: #38BDF8;
        --accent-blue: #3B82F6;
        --green: #10B981;
        --red: #EF4444;
      }

      .stApp {
        background-color: var(--bg-navy);
        color: var(--text-white);
      }

      .block-container {
        padding-top: 3.2rem;
        padding-bottom: 2.5rem;
        max-width: 1180px;
      }

      /* Header */
      .cl-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.75rem;
        margin-bottom: 0.65rem;
      }
      .cl-brand {
        display: flex;
        align-items: center;
        gap: 0.75rem;
      }
      .cl-logo {
        width: 38px;
        height: 38px;
        border-radius: 10px;
        background-color: var(--bg-charcoal);
        border: 1px solid rgba(56, 189, 248, 0.4);
        color: var(--accent-cyan);
        display: grid;
        place-items: center;
        font-weight: 800;
        font-size: 1.05rem;
      }
      .cl-title {
        margin: 0;
        font-size: 1.6rem;
        font-weight: 800;
        color: var(--text-white);
        letter-spacing: -0.02em;
        line-height: 1.1;
      }
      .cl-tagline {
        margin: 0.18rem 0 0 0;
        font-size: 0.88rem;
        color: var(--text-muted);
      }

      /* Section Headings */
      .cl-sec-title {
        margin: 0.2rem 0 0.1rem 0;
        font-size: 1.32rem;
        font-weight: 700;
        color: var(--text-white);
      }
      .cl-sec-question {
        margin: 0 0 0.75rem 0;
        font-size: 0.92rem;
        color: var(--accent-cyan);
        font-weight: 500;
      }

      /* Source Strip */
      .cl-source-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem 1.4rem;
        background-color: var(--bg-charcoal);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 0.52rem 0.9rem;
        font-size: 0.82rem;
        color: var(--text-muted);
        margin-bottom: 0.95rem;
      }
      .cl-source-strip strong {
        color: var(--text-white);
      }

      /* KPI Cards */
      .cl-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.8rem;
      }
      .cl-kpi-card {
        background-color: var(--bg-charcoal);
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
        font-size: 1.48rem;
        font-weight: 800;
        color: var(--text-white);
        letter-spacing: -0.02em;
        line-height: 1.15;
        margin-bottom: 0.42rem;
        word-break: break-word;
      }
      .cl-kpi-badge {
        display: inline-block;
        font-size: 0.76rem;
        font-weight: 700;
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        margin-bottom: 0.34rem;
      }
      .cl-badge-pos {
        background-color: rgba(16, 185, 129, 0.15);
        color: #34D399;
      }
      .cl-badge-neg {
        background-color: rgba(239, 68, 68, 0.15);
        color: #F87171;
      }
      .cl-badge-neutral {
        background-color: rgba(56, 189, 248, 0.14);
        color: var(--accent-cyan);
      }
      .cl-kpi-sub {
        font-size: 0.76rem;
        color: var(--text-muted);
        line-height: 1.35;
      }

      /* Market Overview Rows */
      .cl-row-main {
        font-size: 0.98rem;
        color: var(--text-white);
      }
      .cl-rank {
        color: var(--accent-cyan);
        font-weight: 700;
        font-size: 0.85rem;
      }
      .cl-sym {
        color: var(--text-muted);
        font-size: 0.84rem;
        font-weight: 600;
      }
      .cl-row-price {
        font-size: 1.12rem;
        font-weight: 800;
        color: var(--text-white);
        margin-top: 0.15rem;
      }
      .cl-row-label {
        font-size: 0.74rem;
        color: var(--text-muted);
        margin-bottom: 0.2rem;
      }
      .cl-row-meta {
        font-size: 0.88rem;
        font-weight: 600;
        color: var(--text-white);
      }

      /* Callouts & Card Titles */
      .cl-callout {
        background-color: var(--bg-charcoal);
        border: 1px solid var(--border-subtle);
        border-left: 3px solid var(--accent-cyan);
        border-radius: 10px;
        padding: 0.75rem 1rem;
        font-size: 0.87rem;
        color: var(--text-white);
        line-height: 1.5;
        margin: 0.85rem 0;
      }
      .cl-muted {
        color: var(--text-muted);
        font-size: 0.82rem;
      }
      .cl-card-title {
        font-size: 1.02rem;
        font-weight: 700;
        color: var(--text-white);
        margin: 0 0 0.16rem 0;
      }
      .cl-card-desc {
        font-size: 0.82rem;
        color: var(--text-muted);
        margin: 0 0 0.35rem 0;
      }

      /* Comparison Cards */
      .cl-cmp-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.85rem;
      }
      .cl-cmp-card {
        background-color: var(--bg-charcoal);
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
        color: var(--text-white);
      }
      .cl-cmp-rows {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.5rem 0.75rem;
        font-size: 0.85rem;
        color: var(--text-white);
      }
      .cl-cmp-rows div {
        display: flex;
        flex-direction: column;
      }
      .cl-cmp-rows span {
        color: var(--text-muted);
        font-size: 0.74rem;
      }

      /* Container Cards & Footer */
      div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: var(--bg-charcoal);
        border-color: var(--border-subtle) !important;
        border-radius: 12px;
      }
      .cl-footer {
        margin-top: 1.4rem;
        padding-top: 0.8rem;
        border-top: 1px solid var(--border-subtle);
        font-size: 0.78rem;
        color: var(--text-muted);
        text-align: center;
      }

      @media (max-width: 768px) {
        .block-container {
          padding-top: 3rem;
          padding-left: 0.85rem;
          padding-right: 0.85rem;
        }
        .cl-kpi-grid {
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 0.6rem;
        }
        .cl-kpi-value {
          font-size: 1.2rem;
        }
        .cl-cmp-grid {
          grid-template-columns: 1fr;
        }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_state() -> None:
    if "active_section" not in st.session_state:
        st.session_state["active_section"] = NAV_SECTIONS[0]
    if "main_nav" not in st.session_state:
        st.session_state["main_nav"] = st.session_state["active_section"]
    if "selected_coin_id" not in st.session_state:
        st.session_state["selected_coin_id"] = "bitcoin"
    if "selected_period_days" not in st.session_state:
        st.session_state["selected_period_days"] = DEFAULT_PERIOD

    # Apply any programmatic navigation request BEFORE main_nav widget is instantiated
    if "_nav_target" in st.session_state:
        target = st.session_state.pop("_nav_target")
        if target in NAV_SECTIONS:
            st.session_state["active_section"] = target
            st.session_state["main_nav"] = target


def main() -> None:
    _init_state()

    h_left, h_right = st.columns([3.4, 1])
    with h_left:
        st.markdown(
            f"""
            <div class="cl-header">
              <div class="cl-brand">
                <div class="cl-logo">CL</div>
                <div>
                  <h1 class="cl-title">{APP_NAME}</h1>
                  <p class="cl-tagline">{APP_TAGLINE}</p>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_right:
        if st.button("↻ Refresh Data", width="stretch", key="global_refresh_btn"):
            fetch_market_overview.clear()
            fetch_coin_history.clear()
            st.rerun()

    def _on_nav_change() -> None:
        val = st.session_state.get("main_nav")
        if val in NAV_SECTIONS:
            st.session_state["active_section"] = val

    picked = st.segmented_control(
        "Section",
        options=NAV_SECTIONS,
        label_visibility="collapsed",
        key="main_nav",
        on_change=_on_nav_change,
    )
    if picked and picked in NAV_SECTIONS:
        st.session_state["active_section"] = picked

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

    st.markdown(
        '<div class="cl-footer">'
        "CryptoLens provides historical market observation for learning and analysis only — "
        "historical volatility and returns do not predict future performance, and nothing here is financial advice."
        "</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
