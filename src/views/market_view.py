"""Cryptocurrency Market Explorer with search, category/metric filters, sorting, pagination & sparklines."""

from __future__ import annotations

import streamlit as st

from src.config import CATEGORIES
from src.database import MarketRepository
from src.market_api import fetch_market_coins, fetch_trending_coins
from src.portfolio import get_watchlist_ids, toggle_watchlist
from src.views.helpers import (
    format_compact_usd,
    format_price_usd,
    format_supply,
    is_guest,
    navigate_to,
    pct_span,
    sparkline_svg_or_text,
)


def render_market_view(repo: MarketRepository) -> None:
    st.markdown("### 🌐 Cryptocurrency Market")
    st.caption(
        "Explore cryptocurrencies with live prices, 1h / 24h / 7d changes, 7-day trends, category filters, and watchlist stars."
    )

    user = st.session_state.get("user")
    guest = is_guest()
    watched_ids = get_watchlist_ids(repo, user["user_id"]) if not guest else set()

    # Search & Category Controls
    f1, f2, f3 = st.columns([1.8, 1.3, 1.1])
    with f1:
        query = st.text_input(
            "Search by name or symbol",
            placeholder="e.g., Bitcoin, SOL, AI, DOGE...",
            key="mkt_search",
        ).strip()
    with f2:
        cat_label = st.selectbox("Category", options=list(CATEGORIES.keys()), key="mkt_cat")
    with f3:
        quick_view = st.selectbox(
            "Market View",
            options=["All Coins", "Top Gainers", "Top Losers", "Trending", "Recently Added"],
            key="mkt_quick_view",
        )

    cat_id = CATEGORIES[cat_label]
    with st.spinner("Loading cryptocurrency market data..."):
        coins, source, updated_at = fetch_market_coins(page=1, per_page=100, category_id=cat_id)

    # Search suggestions when user types >= 1 character
    if query:
        q_low = query.lower()
        suggestions = [
            c for c in coins
            if q_low in str(c.get("name", "")).lower() or q_low in str(c.get("symbol", "")).lower()
        ]
        if suggestions:
            sug_cols = st.columns(min(4, len(suggestions)))
            for idx, sug in enumerate(suggestions[:4]):
                if sug_cols[idx].button(
                    f"🔎 {sug['name']} ({str(sug['symbol']).upper()})",
                    key=f"sug_{sug['id']}",
                    width="stretch",
                ):
                    navigate_to("Details", coin_id=sug["id"])
        filtered = suggestions
    else:
        filtered = list(coins)

    # Advanced Filters inside expander (keeps mobile clean!)
    with st.expander("Filters & Sorting Options"):
        af1, af2, af3 = st.columns(3)
        with af1:
            time_horizon = st.radio("Change Timeframe", ["1h", "24h", "7d"], index=1, horizontal=True)
            min_price = st.number_input("Min Price (USD)", min_value=0.0, value=0.0, step=1.0)
            max_price = st.number_input("Max Price (USD, 0 = no limit)", min_value=0.0, value=0.0, step=100.0)
        with af2:
            mcap_filter = st.selectbox(
                "Market Cap Filter",
                ["All", "Large Cap (> $10B)", "Mid Cap ($1B – $10B)", "Small Cap (< $1B)"],
            )
            min_vol_m = st.number_input("Min 24h Volume ($ Millions)", min_value=0.0, value=0.0, step=10.0)
        with af3:
            sort_by = st.selectbox(
                "Sort By",
                ["Market Rank", "Price (USD)", f"{time_horizon} % Change", "Market Cap", "24h Volume"],
            )
            sort_dir = st.radio("Sort Order", ["Ascending", "Descending"], index=0 if sort_by == "Market Rank" else 1, horizontal=True)

    # Apply Quick View filters
    if quick_view == "Trending":
        trending_ids = {t["id"] for t in fetch_trending_coins() if t.get("id")}
        t_filtered = [c for c in filtered if c.get("id") in trending_ids]
        if t_filtered:
            filtered = t_filtered
    elif quick_view == "Recently Added":
        # Lower rank / higher rank number as proxy for newer listings in top 100
        filtered = sorted(filtered, key=lambda c: int(c.get("market_cap_rank") or 9999), reverse=True)
    elif quick_view == "Top Gainers":
        filtered = [c for c in filtered if float(c.get("price_change_percentage_24h_in_currency") or 0) > 0]
        filtered.sort(key=lambda c: float(c.get("price_change_percentage_24h_in_currency") or 0), reverse=True)
    elif quick_view == "Top Losers":
        filtered = [c for c in filtered if float(c.get("price_change_percentage_24h_in_currency") or 0) < 0]
        filtered.sort(key=lambda c: float(c.get("price_change_percentage_24h_in_currency") or 0))

    # Apply Price / Mcap / Volume filters
    if min_price > 0:
        filtered = [c for c in filtered if float(c.get("current_price") or 0) >= min_price]
    if max_price > 0:
        filtered = [c for c in filtered if float(c.get("current_price") or 0) <= max_price]
    if mcap_filter == "Large Cap (> $10B)":
        filtered = [c for c in filtered if float(c.get("market_cap") or 0) >= 10e9]
    elif mcap_filter == "Mid Cap ($1B – $10B)":
        filtered = [c for c in filtered if 1e9 <= float(c.get("market_cap") or 0) < 10e9]
    elif mcap_filter == "Small Cap (< $1B)":
        filtered = [c for c in filtered if float(c.get("market_cap") or 0) < 1e9]
    if min_vol_m > 0:
        filtered = [c for c in filtered if float(c.get("total_volume") or 0) >= min_vol_m * 1e6]

    # Sorting
    pct_field = {
        "1h": "price_change_percentage_1h_in_currency",
        "24h": "price_change_percentage_24h_in_currency",
        "7d": "price_change_percentage_7d_in_currency",
    }[time_horizon]

    if quick_view in {"All Coins", "Trending"}:
        key_map = {
            "Market Rank": lambda c: int(c.get("market_cap_rank") or 99999),
            "Price (USD)": lambda c: float(c.get("current_price") or 0),
            f"{time_horizon} % Change": lambda c: float(c.get(pct_field) or 0),
            "Market Cap": lambda c: float(c.get("market_cap") or 0),
            "24h Volume": lambda c: float(c.get("total_volume") or 0),
        }
        filtered.sort(key=key_map[sort_by], reverse=(sort_dir == "Descending"))

    st.caption(f"Showing **{len(filtered)}** cryptocurrencies · Source: {source} · Updated: {updated_at}")

    if not filtered:
        st.info("No cryptocurrencies matched your filters. Try clearing your search or widening filters.")
        return

    # Pagination
    p1, p2 = st.columns([1, 2])
    per_page = p1.selectbox("Rows per page", [10, 20, 30], index=0, key="mkt_per_page")
    total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
    page_num = p2.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1, key="mkt_page_num")
    start_idx = (page_num - 1) * per_page
    page_items = filtered[start_idx : start_idx + per_page]

    # Responsive Card/Row List (mobile-friendly + rich desktop columns!)
    for coin in page_items:
        cid = coin["id"]
        symbol = str(coin.get("symbol", "")).upper()
        name = coin.get("name", cid)
        rank = coin.get("market_cap_rank") or "—"
        price = coin.get("current_price")
        c1h = coin.get("price_change_percentage_1h_in_currency")
        c24h = coin.get("price_change_percentage_24h_in_currency")
        c7d = coin.get("price_change_percentage_7d_in_currency")
        mcap = coin.get("market_cap")
        vol = coin.get("total_volume")
        supply = coin.get("circulating_supply")
        spark_prices = (coin.get("sparkline_in_7d") or {}).get("price")
        is_watched = cid in watched_ids

        with st.container(border=True):
            col_info, col_perf, col_stats, col_act = st.columns([2.1, 1.7, 1.8, 1.2])
            with col_info:
                img_url = coin.get("image")
                logo_html = (
                    f'<img src="{img_url}" width="26" height="26" style="border-radius:50%;vertical-align:middle;margin-right:8px;" />'
                    if img_url
                    else ""
                )
                st.markdown(
                    f"{logo_html}<strong>#{rank} {name}</strong> <span style='opacity:0.7;'>({symbol})</span><br>"
                    f"<span style='font-size:1.15rem;font-weight:800;'>{format_price_usd(price)}</span>",
                    unsafe_allow_html=True,
                )
            with col_perf:
                st.markdown(
                    f"<span style='font-size:0.82rem;'>1h: {pct_span(c1h)}</span><br>"
                    f"<span style='font-size:0.82rem;'>24h: {pct_span(c24h)}</span> · "
                    f"<span style='font-size:0.82rem;'>7d: {pct_span(c7d)}</span>",
                    unsafe_allow_html=True,
                )
            with col_stats:
                st.markdown(
                    f"<span style='font-size:0.79rem;opacity:0.8;'>MCap: <b>{format_compact_usd(mcap)}</b> · Vol: <b>{format_compact_usd(vol)}</b></span><br>"
                    f"<span style='font-size:0.77rem;opacity:0.75;'>Supply: {format_supply(supply, symbol)}</span> "
                    f"{sparkline_svg_or_text(spark_prices)}",
                    unsafe_allow_html=True,
                )
            with col_act:
                b1, b2 = st.columns(2)
                if b1.button("★" if is_watched else "☆", key=f"star_{cid}", help="Toggle Watchlist", width="stretch"):
                    if guest:
                        st.toast("Sign in to save coins to your Watchlist.")
                    else:
                        added = toggle_watchlist(repo, user["user_id"], cid, symbol, name)
                        st.toast(f"{'Added' if added else 'Removed'} {symbol} {'to' if added else 'from'} Watchlist.")
                        st.rerun()
                if b2.button("Details", key=f"det_{cid}", width="stretch"):
                    navigate_to("Details", coin_id=cid)
