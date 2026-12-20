"""Section 1: Market Overview — Live Prices, Logos, Search Suggestions, Sparklines & Wishlist."""

from __future__ import annotations

import html
import streamlit as st

from src.analytics import format_compact_money, format_money
from src.config import AUTO_REFRESH_SECONDS, COINS_BY_ID
from src.market_api import compute_freshness_status, search_cryptocurrencies
from src.ui_charts import render_coin_logo_html, render_kpi_grid_html, render_sparkline_svg
from src.views.helpers import (
    get_active_currency,
    get_cached_wishlist,
    load_live_market_snapshot,
    register_dynamic_coin,
    render_source_strip,
    sync_coin_selection,
    toggle_wishlist_item,
)


def _render_coin_card(
    coin: dict,
    currency: dict,
    is_watched: bool,
    key_prefix: str,
) -> None:
    chg = float(coin.get("price_change_percentage_24h") or 0.0)
    is_up = chg >= 0
    badge_cls = "cl-badge-pos" if is_up else "cl-badge-neg"
    arrow = "▲" if is_up else "▼"
    rank_txt = f"#{coin['market_cap_rank']}" if coin.get("market_cap_rank") else "—"

    sym = currency["symbol"]
    rate = currency["rate"]
    price_txt = format_money(coin.get("current_price"), symbol=sym, rate=rate)
    mcap_txt = format_compact_money(coin.get("market_cap"), symbol=sym, rate=rate)
    vol_txt = format_compact_money(coin.get("total_volume"), symbol=sym, rate=rate)
    spark_svg = render_sparkline_svg(coin.get("sparkline_7d"), is_positive=is_up)

    logo_url = coin.get("image") or COINS_BY_ID.get(coin["id"], {}).get("logo", "")
    logo_html = render_coin_logo_html(logo_url, coin["symbol"], coin["name"], size=30)

    with st.container(border=True):
        c_left, c_perf, c_stats, c_spark, c_act = st.columns([1.9, 1.1, 1.5, 1.1, 1.25])
        with c_left:
            st.markdown(
                f"<div style='display:flex;align-items:center;gap:10px;'>"
                f"{logo_html}"
                f"<div>"
                f"<div class='cl-row-main'>"
                f"<span class='cl-rank'>{html.escape(str(rank_txt))}</span> "
                f"<strong>{html.escape(coin['name'])}</strong> "
                f"<span class='cl-sym'>{html.escape(coin['symbol'])}</span>"
                f"</div>"
                f"<div class='cl-row-price'>{html.escape(price_txt)}</div>"
                f"</div></div>",
                unsafe_allow_html=True,
            )
        with c_perf:
            st.markdown(
                f"<div class='cl-row-label'>24h Change</div>"
                f"<span class='cl-kpi-badge {badge_cls}'>{arrow} {chg:+.2f}%</span>",
                unsafe_allow_html=True,
            )
        with c_stats:
            st.markdown(
                f"<div class='cl-row-label'>Market Cap / 24h Vol</div>"
                f"<div class='cl-row-meta'>{html.escape(mcap_txt)} · {html.escape(vol_txt)}</div>",
                unsafe_allow_html=True,
            )
        with c_spark:
            st.markdown(
                f"<div class='cl-row-label'>7D Mini Chart</div>{spark_svg}",
                unsafe_allow_html=True,
            )
        with c_act:
            b_star, b_go = st.columns([1, 1.7])
            star_label = "★" if is_watched else "☆"
            if b_star.button(
                star_label,
                key=f"{key_prefix}_star_{coin['id']}",
                help="Add/Remove from Wishlist",
                width="stretch",
            ):
                added = toggle_wishlist_item(coin["id"], coin["symbol"], coin["name"])
                st.toast(f"{'Added' if added else 'Removed'} {coin['symbol']} {'to' if added else 'from'} Wishlist.")
                st.rerun()
            if b_go.button("Analyze", key=f"{key_prefix}_go_{coin['id']}", width="stretch"):
                register_dynamic_coin(coin["id"], coin["name"], coin["symbol"], logo_url)
                sync_coin_selection(coin["id"])
                st.session_state["_nav_target"] = "Price Analysis"
                st.rerun()


def _render_search_suggestions(search_q: str) -> None:
    """Display interactive cryptocurrency search suggestions with logos."""
    if not search_q:
        return
    suggestions = search_cryptocurrencies(search_q, limit=4)
    if not suggestions:
        return

    st.markdown(
        '<div class="cl-row-label" style="margin-bottom:0.35rem;">Search Suggestions — Click to open or analyze:</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(len(suggestions))
    for col, sug in zip(cols, suggestions):
        with col:
            logo_html = render_coin_logo_html(
                sug.get("thumb"), sug["symbol"], sug["name"], size=22
            )
            rank_str = f"#{sug['market_cap_rank']}" if sug.get("market_cap_rank") else "Coin"
            st.markdown(
                f"<div style='display:flex;align-items:center;gap:8px;padding:6px 10px;"
                f"background:#0F172A;border:1px solid rgba(56,189,248,0.25);border-radius:10px 10px 0 0;'>"
                f"{logo_html}"
                f"<div style='min-width:0;'>"
                f"<div style='font-size:0.84rem;font-weight:700;color:#F8FAFC;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>"
                f"{html.escape(sug['name'])}</div>"
                f"<div style='font-size:0.72rem;color:#94A3B8;'>{html.escape(sug['symbol'])} · {html.escape(str(rank_str))}</div>"
                f"</div></div>",
                unsafe_allow_html=True,
            )
            if st.button(
                f"Analyze {sug['symbol']}",
                key=f"sug_btn_{sug['id']}",
                width="stretch",
            ):
                register_dynamic_coin(
                    sug["id"],
                    sug["name"],
                    sug["symbol"],
                    sug.get("thumb", ""),
                )
                sync_coin_selection(sug["id"])
                st.session_state["_nav_target"] = "Price Analysis"
                st.rerun()


def _render_live_market_body(
    search_q: str,
    sort_by: str,
    sort_order: str,
) -> None:
    currency = get_active_currency()
    wishlist = get_cached_wishlist()
    wishlist_ids = tuple(item["coin_id"] for item in wishlist)
    watched_set = set(wishlist_ids)

    payload = load_live_market_snapshot(extra_ids=wishlist_ids)
    if not payload:
        return

    coins = payload["coins"]
    by_id = payload["by_id"]
    freshness = compute_freshness_status(payload)

    render_source_strip(
        source=payload["source"],
        updated_at=payload.get("provider_updated_at") or payload["updated_at"],
        currency_ctx=currency,
        freshness=freshness,
    )
    if payload.get("api_error"):
        st.warning(f"Live refresh issue: {payload['api_error']} — showing previous snapshot.")

    sym = currency["symbol"]
    rate = currency["rate"]

    # Highlight KPIs with official logos (BTC, ETH, SOL, Top 24h Mover)
    best_coin = max(coins, key=lambda c: c["price_change_percentage_24h"])
    highlight_cards = []
    for cid in ("bitcoin", "ethereum", "solana"):
        c = by_id.get(cid)
        if not c:
            continue
        chg = c["price_change_percentage_24h"]
        is_up = chg >= 0
        highlight_cards.append(
            {
                "title": f"{c['name']} ({c['symbol']})",
                "symbol": c["symbol"],
                "logo": c.get("image") or COINS_BY_ID.get(cid, {}).get("logo", ""),
                "value": format_money(c["current_price"], symbol=sym, rate=rate),
                "badge_text": f"{'▲' if is_up else '▼'} {chg:+.2f}% (24h)",
                "badge_tone": "pos" if is_up else "neg",
                "subtitle": f"24h Vol: {format_compact_money(c['total_volume'], symbol=sym, rate=rate)}",
            }
        )

    best_chg = best_coin["price_change_percentage_24h"]
    highlight_cards.append(
        {
            "title": f"Top Mover · {best_coin['symbol']}",
            "symbol": best_coin["symbol"],
            "logo": best_coin.get("image") or COINS_BY_ID.get(best_coin["id"], {}).get("logo", ""),
            "value": f"{best_coin['name']}",
            "badge_text": f"{'▲' if best_chg >= 0 else '▼'} {best_chg:+.2f}% (24h)",
            "badge_tone": "pos" if best_chg >= 0 else "neg",
            "subtitle": f"Price: {format_money(best_coin['current_price'], symbol=sym, rate=rate)}",
        }
    )

    st.markdown(render_kpi_grid_html(highlight_cards), unsafe_allow_html=True)
    st.write("")

    # Live Wishlist Panel
    if wishlist:
        st.markdown(
            f'<div class="cl-subsection-head">★ Live Wishlist ({len(wishlist)})</div>',
            unsafe_allow_html=True,
        )
        for item in wishlist:
            live_coin = by_id.get(item["coin_id"])
            if live_coin:
                _render_coin_card(
                    live_coin,
                    currency=currency,
                    is_watched=True,
                    key_prefix="wl",
                )
        st.write("")

    # Filtered & Sorted Market List
    filtered = [
        c
        for c in coins
        if not search_q
        or search_q in c["name"].lower()
        or search_q in c["symbol"].lower()
        or search_q in c["id"].lower()
    ]

    sort_keys = {
        "Market Rank": lambda c: c.get("market_cap_rank") or 9999,
        "Current Price": lambda c: c["current_price"],
        "24h % Change": lambda c: c["price_change_percentage_24h"],
        "24h Volume": lambda c: c["total_volume"],
        "Market Cap": lambda c: c.get("market_cap") or 0.0,
    }
    filtered.sort(key=sort_keys[sort_by], reverse=(sort_order == "Descending"))

    if not filtered:
        st.info(
            "No coins in the default market list matched your search — click any **Search Suggestion** above to analyze it directly."
        )
        return

    st.markdown(
        f'<div class="cl-subsection-head">Live Market Prices ({len(filtered)})</div>',
        unsafe_allow_html=True,
    )
    for coin in filtered:
        _render_coin_card(
            coin,
            currency=currency,
            is_watched=coin["id"] in watched_set,
            key_prefix="ov",
        )


@st.fragment(run_every=AUTO_REFRESH_SECONDS)
def _auto_refreshing_market_fragment(
    search_q: str,
    sort_by: str,
    sort_order: str,
) -> None:
    _render_live_market_body(search_q, sort_by, sort_order)


def render_market_overview() -> None:
    head_l, head_r = st.columns([3.0, 1.2])
    with head_l:
        st.markdown('<h2 class="cl-sec-title">Market Overview</h2>', unsafe_allow_html=True)
        st.markdown(
            '<p class="cl-sec-question">What is happening in the cryptocurrency market?</p>',
            unsafe_allow_html=True,
        )
    with head_r:
        auto_refresh = st.toggle(
            f"Auto-Refresh ({AUTO_REFRESH_SECONDS}s)",
            value=True,
            key="overview_auto_refresh",
        )

    ctrl1, ctrl2, ctrl3 = st.columns([1.6, 1.2, 1.2])
    with ctrl1:
        search_q = st.text_input(
            "Search Cryptocurrency",
            placeholder="Search by name or symbol (e.g., Bitcoin, SOL, Pepe)...",
            key="overview_search",
        ).strip().lower()
    with ctrl2:
        sort_by = st.selectbox(
            "Sort By",
            options=["Market Rank", "Current Price", "24h % Change", "24h Volume", "Market Cap"],
            key="overview_sort",
        )
    with ctrl3:
        sort_order = st.segmented_control(
            "Order",
            options=["Descending", "Ascending"],
            default="Ascending" if sort_by == "Market Rank" else "Descending",
            key="overview_order",
        ) or "Descending"

    _render_search_suggestions(search_q)

    if auto_refresh:
        _auto_refreshing_market_fragment(search_q, sort_by, sort_order)
    else:
        _render_live_market_body(search_q, sort_by, sort_order)
