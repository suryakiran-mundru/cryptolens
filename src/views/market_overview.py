"""Home Page (Market Overview) — Clean 3-card showcase + tabbed live market table."""

from __future__ import annotations

import html
import streamlit as st

from src.analytics import format_money
from src.config import AUTO_REFRESH_SECONDS, COINS_BY_ID
from src.market_api import (
    compute_freshness_status,
    fetch_batch_market_data,
    fetch_trending_coin_ids,
    search_cryptocurrencies,
)
from src.ui_charts import (
    render_coin_logo_html,
    render_pct_pill_html,
    render_sparkline_svg,
)
from src.views.helpers import (
    get_active_currency,
    get_cached_wishlist,
    load_live_market_snapshot,
    register_dynamic_coin,
    sync_coin_selection,
    toggle_wishlist_item,
)


def _movement_label(chg_24h: float) -> str:
    if chg_24h >= 4.0:
        return "Strong bullish move"
    if chg_24h >= 0.5:
        return "Steady upward move"
    if chg_24h > -0.5:
        return "Consolidating sideways"
    if chg_24h > -3.5:
        return "Slight dip"
    return "Sharp pullback"


def _render_search_suggestions(search_q: str) -> None:
    """Render clickable search suggestions with coin logos when user types."""
    if not search_q:
        return
    suggestions = search_cryptocurrencies(search_q, limit=4)
    if not suggestions:
        return

    cols = st.columns(len(suggestions))
    for col, sug in zip(cols, suggestions):
        with col:
            logo_html = render_coin_logo_html(
                sug.get("thumb"), sug["symbol"], sug["name"], size=20
            )
            with st.container(border=True):
                st.markdown(
                    f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:6px;'>"
                    f"{logo_html}"
                    f"<span style='font-size:0.84rem;font-weight:700;color:#0F172A;'>"
                    f"{html.escape(sug['name'])}</span> "
                    f"<span style='font-size:0.76rem;color:#64748B;'>({html.escape(sug['symbol'])})</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                if st.button(f"Analyze {sug['symbol']}", key=f"sug_btn_{sug['id']}", width="stretch"):
                    register_dynamic_coin(
                        sug["id"], sug["name"], sug["symbol"], sug.get("thumb", "")
                    )
                    sync_coin_selection(sug["id"])
                    st.session_state["_nav_target"] = "Price Analysis"
                    st.rerun()


def _render_featured_cards(by_id: dict[str, dict], coins: list[dict], currency: dict) -> None:
    """Render the 3 top featured coin cards (Solana, Bitcoin, Ethereum) with area sparklines."""
    featured_ids = ["solana", "bitcoin", "ethereum"]
    featured = [by_id[cid] for cid in featured_ids if cid in by_id]
    if len(featured) < 3:
        for c in coins:
            if c not in featured:
                featured.append(c)
            if len(featured) == 3:
                break

    if not featured:
        return

    cols = st.columns(len(featured))
    sym = currency["symbol"]
    rate = currency["rate"]

    for col, coin in zip(cols, featured):
        chg = float(coin.get("price_change_percentage_24h") or 0.0)
        is_up = chg >= 0
        logo_url = coin.get("image") or COINS_BY_ID.get(coin["id"], {}).get("logo", "")
        logo_html = render_coin_logo_html(logo_url, coin["symbol"], coin["name"], size=24)
        price_txt = format_money(coin.get("current_price"), symbol=sym, rate=rate)
        pill_html = render_pct_pill_html(chg)
        spark_html = render_sparkline_svg(
            coin.get("sparkline_7d"), is_positive=is_up, width=240, height=64, fill_area=True
        )
        sub_txt = _movement_label(chg)

        with col:
            with st.container(border=True):
                h_l, h_r = st.columns([4, 1])
                with h_l:
                    st.markdown(
                        f'<div class="cl-feat-title">{logo_html}'
                        f'<span>{html.escape(coin["name"])} ({html.escape(coin["symbol"])})</span></div>',
                        unsafe_allow_html=True,
                    )
                with h_r:
                    if st.button("↗", key=f"feat_go_{coin['id']}", help=f"Analyze {coin['name']}"):
                        register_dynamic_coin(coin["id"], coin["name"], coin["symbol"], logo_url)
                        sync_coin_selection(coin["id"])
                        st.session_state["_nav_target"] = "Price Analysis"
                        st.rerun()

                st.markdown(
                    f'<div class="cl-feat-price-row">'
                    f'<span class="cl-feat-price">{html.escape(price_txt)}</span>'
                    f'{pill_html}'
                    f'</div>'
                    f'<div class="cl-feat-sub">{html.escape(sub_txt)}</div>'
                    f'{spark_html}',
                    unsafe_allow_html=True,
                )


@st.fragment(run_every=AUTO_REFRESH_SECONDS)
def _render_live_market_fragment(search_q: str) -> None:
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

    # Top 3 Featured Coin Cards
    _render_featured_cards(by_id, coins, currency)

    # Market Table Card (Top / Trending / Most visited / Filter)
    with st.container(border=True):
        tab_col, meta_col = st.columns([3.2, 1.4])
        with tab_col:
            active_tab = (
                st.segmented_control(
                    "Market Tab",
                    options=["☆ Top", "🚀 Trending", "👁 Most visited"],
                    default="☆ Top",
                    label_visibility="collapsed",
                    key="home_market_tab",
                )
                or "☆ Top"
            )
        with meta_col:
            show_filter = st.toggle("Filter & Sort", value=False, key="home_filter_toggle")

        sort_by = "Market Rank"
        sort_order = "Ascending"
        if show_filter:
            fc1, fc2 = st.columns(2)
            sort_by = fc1.selectbox(
                "Sort By",
                options=["Market Rank", "Price", "01h %", "24h %", "07d %"],
                key="home_sort_by",
            )
            sort_order = (
                fc2.segmented_control(
                    "Order",
                    options=["Ascending", "Descending"],
                    default="Ascending" if sort_by == "Market Rank" else "Descending",
                    key="home_sort_order",
                )
                or "Ascending"
            )

        # Filter coins by tab + search query
        rows = list(coins)
        if active_tab == "🚀 Trending":
            trend_ids = fetch_trending_coin_ids()
            trend_rows = [by_id[cid] for cid in trend_ids if cid in by_id]
            if trend_rows:
                rows = trend_rows
        elif active_tab == "👁 Most visited":
            rows = sorted(rows, key=lambda c: float(c.get("total_volume") or 0), reverse=True)

        if search_q:
            rows = [
                c
                for c in rows
                if search_q in c["name"].lower()
                or search_q in c["symbol"].lower()
                or search_q in c["id"].lower()
            ]

        if active_tab != "👁 Most visited" or show_filter:
            key_map = {
                "Market Rank": lambda c: c.get("market_cap_rank") or 9999,
                "Price": lambda c: float(c.get("current_price") or 0),
                "01h %": lambda c: float(c.get("price_change_percentage_1h") or -9999),
                "24h %": lambda c: float(c.get("price_change_percentage_24h") or -9999),
                "07d %": lambda c: float(c.get("price_change_percentage_7d") or -9999),
            }
            rows.sort(key=key_map[sort_by], reverse=(sort_order == "Descending"))

        # Clean Table Header aligned with row columns
        price_col_label = f"Price ({currency['code']})"
        hdr_cols, hdr_act = st.columns([6.2, 1.1])
        with hdr_cols:
            st.markdown(
                f"""
                <div class="cl-tbl-head">
                  <span>#</span>
                  <span>Asset</span>
                  <span>{html.escape(price_col_label)}</span>
                  <span class="cl-hide-mobile">01h %</span>
                  <span>24h %</span>
                  <span class="cl-hide-mobile">07d %</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with hdr_act:
            st.markdown(
                '<div class="cl-tbl-head" style="grid-template-columns:1fr;text-align:center;"><span>Actions</span></div>',
                unsafe_allow_html=True,
            )

        if not rows:
            st.info("No matching coins in the table — use a search suggestion above to analyze directly.")
        else:
            sym = currency["symbol"]
            rate = currency["rate"]
            for idx, coin in enumerate(rows, start=1):
                rank_val = coin.get("market_cap_rank") or idx
                logo_url = coin.get("image") or COINS_BY_ID.get(coin["id"], {}).get("logo", "")
                logo_html = render_coin_logo_html(logo_url, coin["symbol"], coin["name"], size=24)
                price_txt = format_money(coin.get("current_price"), symbol=sym, rate=rate)
                p1h = render_pct_pill_html(coin.get("price_change_percentage_1h"))
                p24h = render_pct_pill_html(coin.get("price_change_percentage_24h"))
                p7d = render_pct_pill_html(coin.get("price_change_percentage_7d"))

                r_col, act_col = st.columns([6.2, 1.1])
                with r_col:
                    st.markdown(
                        f"""
                        <div class="cl-tbl-row">
                          <span style="color:#64748B;font-weight:600;">{rank_val}</span>
                          <span class="cl-tbl-asset">
                            {logo_html}
                            <span>{html.escape(coin['name'])} <span class="cl-tbl-sym">({html.escape(coin['symbol'])})</span></span>
                          </span>
                          <span class="cl-tbl-price">{html.escape(price_txt)}</span>
                          <span class="cl-hide-mobile">{p1h}</span>
                          <span>{p24h}</span>
                          <span class="cl-hide-mobile">{p7d}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with act_col:
                    b1, b2 = st.columns(2)
                    is_w = coin["id"] in watched_set
                    if b1.button("★" if is_w else "☆", key=f"tbl_star_{coin['id']}", help="Watchlist"):
                        toggle_wishlist_item(coin["id"], coin["symbol"], coin["name"])
                        st.rerun()
                    if b2.button("↗", key=f"tbl_go_{coin['id']}", help=f"Analyze {coin['symbol']}"):
                        register_dynamic_coin(coin["id"], coin["name"], coin["symbol"], logo_url)
                        sync_coin_selection(coin["id"])
                        st.session_state["_nav_target"] = "Price Analysis"
                        st.rerun()

        # Subtle freshness footer inside table card
        status_txt = (
            f"● Stale Data · {payload['source']} · {payload.get('provider_updated_at') or payload['updated_at']}"
            if freshness["is_stale"]
            else f"● Live Market (API Periodic) · {payload['source']} · Updated {payload.get('provider_updated_at') or payload['updated_at']}"
        )
        st.caption(status_txt)


def render_market_overview() -> None:
    # Top Search Bar + Subtle Refresh matching screenshot
    s_col, r_col = st.columns([5.2, 0.9])
    with s_col:
        search_q = st.text_input(
            "Search",
            placeholder="🔍  Search cryptocurrency (e.g., Bitcoin, Solana, Litecoin)...",
            label_visibility="collapsed",
            key="overview_search",
        ).strip().lower()
    with r_col:
        if st.button("↻ Refresh", width="stretch", key="home_refresh_btn"):
            fetch_batch_market_data.clear()
            fetch_trending_coin_ids.clear()
            search_cryptocurrencies.clear()
            st.rerun()

    _render_search_suggestions(search_q)

    st.markdown(
        '<div class="cl-page-head"><span class="cl-page-chevron">&gt;</span> Market Overview</div>',
        unsafe_allow_html=True,
    )

    _render_live_market_fragment(search_q)
