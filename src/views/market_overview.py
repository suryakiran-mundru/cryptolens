"""Section 1: Market Overview — What is happening in the cryptocurrency market?"""

from __future__ import annotations

import html
import streamlit as st

from src.analytics import format_compact_usd, format_usd
from src.market_api import MarketAPIError, fetch_market_overview
from src.ui_charts import render_kpi_grid_html
from src.views.helpers import render_source_strip, sync_coin_selection


def render_market_overview() -> None:
    st.markdown('<h2 class="cl-sec-title">Market Overview</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">What is happening in the cryptocurrency market?</p>',
        unsafe_allow_html=True,
    )

    try:
        data = fetch_market_overview()
    except MarketAPIError as exc:
        st.error(str(exc))
        if st.button("Retry Market Overview", key="retry_mkt_overview"):
            fetch_market_overview.clear()
            st.rerun()
        return

    coins = data["coins"]
    render_source_strip(data["source"], data["updated_at"])

    # Quick top highlights for BTC, ETH, SOL, and best 24h mover
    by_id = {c["id"]: c for c in coins}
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
                "value": format_usd(c["current_price"]),
                "badge_text": f"{'▲' if is_up else '▼'} {chg:+.2f}% (24h)",
                "badge_tone": "pos" if is_up else "neg",
                "subtitle": f"24h Vol: {format_compact_usd(c['total_volume'])}",
            }
        )

    best_chg = best_coin["price_change_percentage_24h"]
    highlight_cards.append(
        {
            "title": "Top 24h Mover",
            "value": f"{best_coin['name']} ({best_coin['symbol']})",
            "badge_text": f"{'▲' if best_chg >= 0 else '▼'} {best_chg:+.2f}% (24h)",
            "badge_tone": "pos" if best_chg >= 0 else "neg",
            "subtitle": f"Price: {format_usd(best_coin['current_price'])}",
        }
    )

    st.markdown(render_kpi_grid_html(highlight_cards), unsafe_allow_html=True)
    st.write("")

    # Search, Sort & Coin Selection Controls (instant client-side filtering — zero extra API calls)
    ctrl1, ctrl2, ctrl3 = st.columns([1.6, 1.2, 1.2])
    with ctrl1:
        search_q = st.text_input(
            "Search Cryptocurrency",
            placeholder="Search by name or symbol (e.g., BTC, Solana)...",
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

    filtered = [
        c
        for c in coins
        if not search_q
        or search_q in c["name"].lower()
        or search_q in c["symbol"].lower()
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
        st.info("No popular cryptocurrencies matched your search.")
        return

    # Responsive Fintech Market List + Quick Select into Analysis
    for coin in filtered:
        chg = coin["price_change_percentage_24h"]
        is_up = chg >= 0
        badge_cls = "cl-badge-pos" if is_up else "cl-badge-neg"
        arrow = "▲" if is_up else "▼"
        rank_txt = f"#{coin['market_cap_rank']}" if coin.get("market_cap_rank") else "—"
        mcap_txt = format_compact_usd(coin.get("market_cap"))

        with st.container(border=True):
            c_left, c_mid, c_right, c_btn = st.columns([2.0, 1.4, 1.7, 1.1])
            with c_left:
                st.markdown(
                    f"<div class='cl-row-main'>"
                    f"<span class='cl-rank'>{html.escape(str(rank_txt))}</span> "
                    f"<strong>{html.escape(coin['name'])}</strong> "
                    f"<span class='cl-sym'>{html.escape(coin['symbol'])}</span>"
                    f"</div>"
                    f"<div class='cl-row-price'>{html.escape(format_usd(coin['current_price']))}</div>",
                    unsafe_allow_html=True,
                )
            with c_mid:
                st.markdown(
                    f"<div class='cl-row-label'>24h Change</div>"
                    f"<span class='cl-kpi-badge {badge_cls}'>{arrow} {chg:+.2f}%</span>",
                    unsafe_allow_html=True,
                )
            with c_right:
                st.markdown(
                    f"<div class='cl-row-label'>Market Cap / 24h Vol</div>"
                    f"<div class='cl-row-meta'>{html.escape(mcap_txt)} · {html.escape(format_compact_usd(coin['total_volume']))}</div>",
                    unsafe_allow_html=True,
                )
            with c_btn:
                if st.button("Analyze", key=f"ov_analyze_{coin['id']}", width="stretch"):
                    sync_coin_selection(coin["id"])
                    st.session_state["_nav_target"] = "Price Analysis"
                    st.rerun()
