"""Shared UI selectors, currency context, Wishlist state, and cached data loaders."""

from __future__ import annotations

import secrets
from typing import Any

import streamlit as st

from src.config import COINS_BY_ID, DEFAULT_PERIOD, PERIOD_OPTIONS, POPULAR_COINS
from src.database import DatabaseError, get_repository
from src.fx_service import get_currency_context
from src.market_api import (
    MarketAPIError,
    compute_freshness_status,
    fetch_coin_history,
    fetch_market_overview,
)

_SECTION_PREFIXES = ("price", "vol", "volume")


def get_active_currency() -> dict[str, Any]:
    """Return active currency code, symbol, and live FX multiplier from session state."""
    code = st.session_state.get("currency_code", "USD")
    return get_currency_context(code)


def get_wishlist_client_id() -> str:
    """Resolve persistent Wishlist client identifier via session state and URL query param."""
    if "wishlist_client_id" in st.session_state:
        return st.session_state["wishlist_client_id"]

    qp_wl = None
    try:
        qp_wl = st.query_params.get("wl")
    except Exception:
        qp_wl = None

    if qp_wl and str(qp_wl).strip():
        cid = str(qp_wl).strip()[:32]
    else:
        cid = f"cl_{secrets.token_hex(6)}"
        try:
            st.query_params["wl"] = cid
        except Exception:
            pass

    st.session_state["wishlist_client_id"] = cid
    return cid


def get_cached_wishlist() -> list[dict[str, str]]:
    """Retrieve Wishlist once per session and cache in session_state to avoid repeated DB queries."""
    if "wishlist_cache" in st.session_state:
        return st.session_state["wishlist_cache"]

    cid = get_wishlist_client_id()
    try:
        repo = get_repository()
        items = repo.get_wishlist(cid)
    except DatabaseError:
        items = []
    st.session_state["wishlist_cache"] = items
    return items


def toggle_wishlist_item(coin_id: str, coin_symbol: str, coin_name: str) -> bool:
    """Toggle a coin in persistent DB Wishlist and update session cache immediately."""
    cid = get_wishlist_client_id()
    try:
        repo = get_repository()
        added = repo.toggle_wishlist_coin(cid, coin_id, coin_symbol, coin_name)
        st.session_state["wishlist_cache"] = repo.get_wishlist(cid)
        return added
    except DatabaseError:
        # Session fallback if DB is temporarily unreachable
        current = list(get_cached_wishlist())
        exists = any(item["coin_id"] == coin_id for item in current)
        if exists:
            st.session_state["wishlist_cache"] = [i for i in current if i["coin_id"] != coin_id]
            return False
        current.insert(
            0,
            {"coin_id": coin_id, "coin_symbol": coin_symbol.upper(), "coin_name": coin_name, "added_at": ""},
        )
        st.session_state["wishlist_cache"] = current
        return True


def load_live_market_snapshot(extra_ids: tuple[str, ...] = ()) -> dict[str, Any] | None:
    """Fetch fresh batch market snapshot; gracefully falls back to stale session snapshot on outage."""
    try:
        payload = fetch_market_overview(extra_ids=extra_ids)
        st.session_state["last_good_market"] = payload
        return payload
    except MarketAPIError as exc:
        stale = st.session_state.get("last_good_market")
        if stale:
            degraded = dict(stale)
            degraded["is_stale"] = True
            degraded["api_error"] = str(exc)
            return degraded
        st.error(str(exc))
        return None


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


def render_source_strip(
    source: str,
    updated_at: str,
    date_range: str = "",
    currency_ctx: dict[str, Any] | None = None,
    freshness: dict[str, Any] | None = None,
) -> None:
    badge_html = ""
    if freshness:
        if freshness["is_stale"]:
            badge_html = '<span class="cl-status-pill cl-status-stale">● Stale Data</span>'
        else:
            badge_html = f'<span class="cl-status-pill cl-status-live">● {freshness["label"]}</span>'

    range_html = f"<span><strong>Period:</strong> {date_range}</span>" if date_range else ""
    fx_html = ""
    if currency_ctx and currency_ctx["code"] != "USD":
        fx_html = (
            f"<span><strong>FX Rate:</strong> 1 USD = {currency_ctx['symbol']}"
            f"{currency_ctx['rate']:,.4f} ({currency_ctx['code']})</span>"
        )

    st.markdown(
        f"""
        <div class="cl-source-strip">
          {badge_html}
          <span><strong>Source:</strong> {source}</span>
          {range_html}
          {fx_html}
          <span><strong>Updated:</strong> {updated_at}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if freshness and freshness["is_stale"] and not range_html:
        st.warning("Showing cached market data because live refresh was temporarily unavailable.")
    if currency_ctx and currency_ctx.get("fx_warning"):
        st.warning(currency_ctx["fx_warning"])


def render_freshness_status_for(payload: dict[str, Any]) -> dict[str, Any]:
    return compute_freshness_status(payload)
