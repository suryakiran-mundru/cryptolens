"""Shared UI selectors and cached data loaders for the 5 CryptoLens views."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.config import COINS_BY_ID, DEFAULT_PERIOD, PERIOD_OPTIONS, POPULAR_COINS
from src.market_api import MarketAPIError, fetch_coin_history

_SECTION_PREFIXES = ("price", "vol", "volume")


def sync_coin_selection(coin_id: str) -> None:
    """Keep selected coin synchronized across Price, Volatility, and Volume views."""
    st.session_state["selected_coin_id"] = coin_id
    for prefix in _SECTION_PREFIXES:
        st.session_state[f"{prefix}_coin"] = coin_id


def sync_period_selection(period_days: int) -> None:
    """Keep 7D / 30D period synchronized across Price, Volatility, and Volume views."""
    st.session_state["selected_period_days"] = int(period_days)
    for prefix in _SECTION_PREFIXES:
        st.session_state[f"{prefix}_period"] = int(period_days)


def render_coin_and_period_controls(key_prefix: str) -> tuple[dict[str, str], int]:
    """Render synchronized Cryptocurrency + 7D/30D period controls."""
    coin_ids = [c["id"] for c in POPULAR_COINS]
    default_coin = st.session_state.get("selected_coin_id", "bitcoin")
    if default_coin not in COINS_BY_ID:
        default_coin = "bitcoin"

    default_period = int(st.session_state.get("selected_period_days", DEFAULT_PERIOD))
    if default_period not in PERIOD_OPTIONS:
        default_period = DEFAULT_PERIOD

    coin_key = f"{key_prefix}_coin"
    period_key = f"{key_prefix}_period"
    if coin_key not in st.session_state:
        st.session_state[coin_key] = default_coin
    if period_key not in st.session_state:
        st.session_state[period_key] = default_period

    def _on_coin_change() -> None:
        sync_coin_selection(st.session_state[coin_key])

    def _on_period_change() -> None:
        val = st.session_state[period_key]
        if val in PERIOD_OPTIONS:
            sync_period_selection(int(val))

    c1, c2 = st.columns([1.6, 1.1])
    with c1:
        picked_id = st.selectbox(
            "Select Cryptocurrency",
            options=coin_ids,
            format_func=lambda cid: f"{COINS_BY_ID[cid]['name']} ({COINS_BY_ID[cid]['symbol']})",
            key=coin_key,
            on_change=_on_coin_change,
        )
    with c2:
        picked_period = (
            st.segmented_control(
                "Analysis Period",
                options=PERIOD_OPTIONS,
                format_func=lambda d: f"{d} Days",
                key=period_key,
                on_change=_on_period_change,
            )
            or default_period
        )

    st.session_state["selected_coin_id"] = picked_id
    st.session_state["selected_period_days"] = int(picked_period)
    return COINS_BY_ID[picked_id], int(picked_period)


def load_coin_history_or_error(coin_id: str) -> dict[str, Any] | None:
    """Load cached historical data for one coin with graceful error display."""
    try:
        return fetch_coin_history(coin_id)
    except MarketAPIError as exc:
        st.error(str(exc))
        if st.button("Retry Loading Data", key=f"retry_{coin_id}"):
            fetch_coin_history.clear()
            st.rerun()
        return None


def render_source_strip(source: str, updated_at: str, date_range: str = "") -> None:
    range_html = f"<span><strong>Period:</strong> {date_range}</span>" if date_range else ""
    st.markdown(
        f"""
        <div class="cl-source-strip">
          <span><strong>Source:</strong> {source}</span>
          {range_html}
          <span><strong>Updated:</strong> {updated_at}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
