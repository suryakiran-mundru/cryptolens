"""Shared UI selectors, currency context, coin registry, Wishlist state, and cached loaders."""

from __future__ import annotations

import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Any

import streamlit as st

from src.config import (
    COINS_BY_ID,
    DEFAULT_PERIOD,
    HISTORY_LOOKBACK_DAYS,
    MAX_CUSTOM_LOOKBACK_DAYS,
    PERIOD_MODE_OPTIONS,
    POPULAR_COINS,
)
from src.database import DatabaseError, get_repository
from src.fx_service import get_currency_context
from src.market_api import (
    MarketAPIError,
    compute_freshness_status,
    fetch_coin_history,
    fetch_market_overview,
)
from src.ui_charts import render_coin_logo_html

_SECTION_PREFIXES = ("price", "vol", "volume")


def get_available_coins_map() -> dict[str, dict[str, str]]:
    """Return POPULAR_COINS merged with any dynamically searched coins in this session."""
    merged = {c["id"]: dict(c) for c in POPULAR_COINS}
    extra = st.session_state.get("extra_coins", {})
    for cid, meta in extra.items():
        if cid not in merged:
            merged[cid] = dict(meta)
    return merged


def register_dynamic_coin(coin_id: str, name: str, symbol: str, logo: str = "") -> None:
    """Remember a searched coin so it remains selectable across analysis & comparison tabs."""
    extra = dict(st.session_state.get("extra_coins", {}))
    if coin_id not in COINS_BY_ID:
        extra[coin_id] = {
            "id": coin_id,
            "symbol": symbol.upper(),
            "name": name,
            "coinbase_product_id": "",
            "color": "#38BDF8",
            "logo": logo,
        }
        st.session_state["extra_coins"] = extra


def get_active_currency() -> dict[str, Any]:
    """Return active currency code, symbol, and live FX multiplier from session state."""
    code = st.session_state.get("currency_code", "USD")
    return get_currency_context(code)


def get_wishlist_client_id() -> str:
    """Resolve persistent Wishlist key: `user:<id>` when signed in, or `guest:<id>`."""
    user = st.session_state.get("user")
    if user and user.get("user_id"):
        cid = f"user:{user['user_id']}"
        st.session_state["wishlist_client_id"] = cid
        return cid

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
    """Retrieve Wishlist once per session and cache in session_state."""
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
    dynamic_ids = tuple(st.session_state.get("extra_coins", {}).keys())
    combined_extra = tuple(dict.fromkeys(list(extra_ids) + list(dynamic_ids)))
    try:
        payload = fetch_market_overview(extra_ids=combined_extra)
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


def sync_period_mode(mode: str) -> None:
    """Keep 7 Days / 30 Days / Custom mode synchronized across sections."""
    st.session_state["period_mode"] = mode
    if mode == "7 Days":
        st.session_state["selected_period_days"] = 7
    elif mode == "30 Days":
        st.session_state["selected_period_days"] = 30
    for prefix in _SECTION_PREFIXES + ("cmp",):
        st.session_state[f"{prefix}_period_mode"] = mode


def render_period_selector_with_custom(key_prefix: str) -> dict[str, Any]:
    """Render 7 Days / 30 Days / Custom time-period selector with custom Start & End dates."""
    default_mode = st.session_state.get("period_mode", "30 Days")
    if default_mode not in PERIOD_MODE_OPTIONS:
        default_mode = "30 Days"

    mode_key = f"{key_prefix}_period_mode"
    if mode_key not in st.session_state:
        st.session_state[mode_key] = default_mode

    def _on_mode_change() -> None:
        val = st.session_state.get(mode_key)
        if val in PERIOD_MODE_OPTIONS:
            sync_period_mode(val)

    mode = (
        st.segmented_control(
            "Time Period",
            options=PERIOD_MODE_OPTIONS,
            key=mode_key,
            on_change=_on_mode_change,
        )
        or default_mode
    )
    st.session_state["period_mode"] = mode

    today_utc = datetime.now(timezone.utc).date()
    min_allowed = today_utc - timedelta(days=MAX_CUSTOM_LOOKBACK_DAYS)

    if mode == "7 Days":
        return {
            "mode": mode,
            "period_days": 7,
            "start_date": None,
            "end_date": None,
            "lookback_days": HISTORY_LOOKBACK_DAYS,
            "label": "7 Days",
        }
    if mode == "30 Days":
        return {
            "mode": mode,
            "period_days": 30,
            "start_date": None,
            "end_date": None,
            "lookback_days": HISTORY_LOOKBACK_DAYS,
            "label": "30 Days",
        }

    # Custom date range
    default_start = st.session_state.get("custom_start_date", today_utc - timedelta(days=14))
    default_end = st.session_state.get("custom_end_date", today_utc)
    if default_start < min_allowed:
        default_start = min_allowed
    if default_end > today_utc:
        default_end = today_utc
    if default_start >= default_end:
        default_start = default_end - timedelta(days=7)

    dc1, dc2 = st.columns(2)
    with dc1:
        custom_start: date = st.date_input(
            "Custom Start Date",
            value=default_start,
            min_value=min_allowed,
            max_value=today_utc - timedelta(days=1),
            key=f"{key_prefix}_custom_start",
        )
    with dc2:
        custom_end: date = st.date_input(
            "Custom End Date",
            value=default_end,
            min_value=min_allowed + timedelta(days=1),
            max_value=today_utc,
            key=f"{key_prefix}_custom_end",
        )

    st.session_state["custom_start_date"] = custom_start
    st.session_state["custom_end_date"] = custom_end

    days_needed = max(HISTORY_LOOKBACK_DAYS, (today_utc - custom_start).days + 4)
    span_days = max(1, (custom_end - custom_start).days)
    return {
        "mode": "Custom",
        "period_days": span_days,
        "start_date": custom_start,
        "end_date": custom_end,
        "lookback_days": min(MAX_CUSTOM_LOOKBACK_DAYS, days_needed),
        "label": f"{custom_start.strftime('%b %d')} – {custom_end.strftime('%b %d')} ({span_days}D)",
    }


def render_coin_and_period_controls(key_prefix: str) -> tuple[dict[str, str], dict[str, Any]]:
    """Render synchronized Cryptocurrency (with logo) + 7D / 30D / Custom period controls."""
    coins_map = get_available_coins_map()
    coin_ids = list(coins_map.keys())
    default_coin = st.session_state.get("selected_coin_id", "bitcoin")
    if default_coin not in coins_map:
        default_coin = "bitcoin"

    coin_key = f"{key_prefix}_coin"
    if coin_key not in st.session_state or st.session_state[coin_key] not in coins_map:
        st.session_state[coin_key] = default_coin

    def _on_coin_change() -> None:
        sync_coin_selection(st.session_state[coin_key])

    c1, c2 = st.columns([1.45, 1.35])
    with c1:
        picked_id = st.selectbox(
            "Select Cryptocurrency",
            options=coin_ids,
            format_func=lambda cid: f"{coins_map[cid]['name']} ({coins_map[cid]['symbol']})",
            key=coin_key,
            on_change=_on_coin_change,
        )
    with c2:
        period_cfg = render_period_selector_with_custom(key_prefix)

    st.session_state["selected_coin_id"] = picked_id
    coin = coins_map[picked_id]
    return coin, period_cfg


def render_selected_coin_header(coin: dict[str, str], live_coin: dict[str, Any] | None = None) -> None:
    """Display selected cryptocurrency's official logo, name, and symbol cleanly."""
    logo = (live_coin or {}).get("image") or coin.get("logo", "")
    logo_html = render_coin_logo_html(logo, coin["symbol"], coin["name"], size=30)
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:10px;margin:0.15rem 0 0.55rem 0;">'
        f'{logo_html}<span style="font-size:1.08rem;font-weight:700;color:#F8FAFC;">'
        f'{coin["name"]} <span style="color:#94A3B8;font-weight:600;">({coin["symbol"]})</span>'
        f'</span></div>',
        unsafe_allow_html=True,
    )


def load_coin_history_or_error(
    coin_id: str, lookback_days: int = HISTORY_LOOKBACK_DAYS
) -> dict[str, Any] | None:
    """Load cached historical data for one coin with graceful error display."""
    try:
        return fetch_coin_history(coin_id, lookback_days=lookback_days)
    except MarketAPIError as exc:
        st.error(str(exc))
        if st.button("Retry Loading Data", key=f"retry_{coin_id}_{lookback_days}"):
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
