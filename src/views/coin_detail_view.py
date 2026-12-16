"""Individual Cryptocurrency Details view with Line/Candlestick charts, stats, news & actions."""

from __future__ import annotations

from datetime import date
import streamlit as st

from src.analytics import format_usd
from src.config import CHART_RANGES
from src.database import MarketRepository
from src.market_api import (
    fetch_coin_chart_and_ohlc,
    fetch_coin_details,
    fetch_crypto_news,
    fetch_market_coins,
)
from src.portfolio import (
    add_holding,
    create_price_alert,
    get_watchlist_ids,
    list_user_portfolios,
    record_recently_viewed,
    toggle_watchlist,
)
from src.ui_charts import render_kpi_grid_html
from src.views.helpers import (
    PLOTLY_MOBILE_CONFIG,
    build_candlestick_figure,
    build_detail_price_figure,
    format_compact_usd,
    format_price_usd,
    format_supply,
    is_guest,
    navigate_to,
    pct_span,
)


def render_coin_detail_view(repo: MarketRepository) -> None:
    user = st.session_state.get("user")
    guest = is_guest()

    market_coins, _, _ = fetch_market_coins(page=1, per_page=50)
    coin_options = {c["id"]: f"{c['name']} ({str(c['symbol']).upper()})" for c in market_coins}

    selected_id = st.session_state.get("selected_coin_id") or "bitcoin"
    if selected_id not in coin_options:
        coin_options[selected_id] = selected_id.replace("-", " ").title()

    top_l, top_r = st.columns([1, 2.2])
    if top_l.button("← Back to Market", width="stretch"):
        navigate_to("Market")
    picked_id = top_r.selectbox(
        "Select Cryptocurrency",
        options=list(coin_options.keys()),
        index=list(coin_options.keys()).index(selected_id),
        format_func=lambda cid: coin_options[cid],
        label_visibility="collapsed",
        key="detail_coin_picker",
    )
    if picked_id != selected_id:
        st.session_state["selected_coin_id"] = picked_id
        st.rerun()

    with st.spinner(f"Loading details for {coin_options[picked_id]}..."):
        details = fetch_coin_details(picked_id)

    # Record recently viewed
    if not guest:
        record_recently_viewed(repo, user["user_id"], details["id"], details["symbol"], details["name"])
    else:
        recent = [r for r in st.session_state.get("guest_recent", []) if r["coin_id"] != details["id"]]
        recent.insert(0, {"coin_id": details["id"], "coin_symbol": details["symbol"], "coin_name": details["name"]})
        st.session_state["guest_recent"] = recent[:5]

    # Header with Logo, Price & Action Buttons
    h1, h2 = st.columns([2.2, 1.5])
    with h1:
        img = f'<img src="{details["image"]}" width="40" height="40" style="border-radius:50%;vertical-align:middle;margin-right:10px;" />' if details.get("image") else ""
        rank_badge = f"Rank #{details['market_cap_rank']}" if details.get("market_cap_rank") else "Unranked"
        st.markdown(
            f"{img}<span style='font-size:1.6rem;font-weight:800;vertical-align:middle;'>{details['name']} ({details['symbol']})</span> "
            f"<span class='cl-kpi-badge cl-badge-neutral'>{rank_badge}</span><br>"
            f"<span style='font-size:1.9rem;font-weight:800;'>{format_price_usd(details['current_price'])}</span> "
            f"{pct_span(details['change_24h'])} <span style='font-size:0.82rem;opacity:0.7;'>(24h)</span>",
            unsafe_allow_html=True,
        )

    with h2:
        watched_ids = get_watchlist_ids(repo, user["user_id"]) if not guest else set()
        is_watched = details["id"] in watched_ids
        a1, a2 = st.columns(2)
        watch_label = "★ In Watchlist" if is_watched else "☆ Add Watchlist"
        if a1.button(watch_label, width="stretch", key="det_watch_btn"):
            if guest:
                st.warning("Sign in to save to your Watchlist.")
            else:
                added = toggle_watchlist(repo, user["user_id"], details["id"], details["symbol"], details["name"])
                st.toast(f"{'Added' if added else 'Removed'} {details['symbol']}.")
                st.rerun()
        if a2.button("⚖️ Compare Coin", width="stretch", key="det_cmp_btn"):
            navigate_to("Coinbase Compare")

    # Chart Time Range & Chart Type (Line vs Candlestick)
    r_col, t_col = st.columns([2.3, 1])
    with r_col:
        range_key = st.segmented_control(
            "Chart Range",
            options=list(CHART_RANGES.keys()),
            default="30D",
            key="detail_range",
        ) or "30D"
    with t_col:
        chart_mode = st.radio(
            "Chart Style",
            ["Price Line", "Candlestick (OHLC)"],
            horizontal=True,
            key="detail_chart_mode",
        )

    price_df, ohlc_df, chart_src = fetch_coin_chart_and_ohlc(details["id"], range_key)

    # Calculate price volatility over selected chart series
    vol_pct = 0.0
    if len(price_df) > 2:
        rets = price_df["price_usd"].pct_change().dropna() * 100.0
        vol_pct = float(rets.std(ddof=1)) if len(rets) > 1 else 0.0

    with st.container(border=True):
        st.markdown(
            f'<p class="cl-card-title">{details["name"]} — {CHART_RANGES[range_key]["label"]} Chart</p>'
            f'<p class="cl-card-desc">Source: {chart_src} · Period volatility (std dev): {vol_pct:.2f}%</p>',
            unsafe_allow_html=True,
        )
        if chart_mode == "Candlestick (OHLC)":
            if not ohlc_df.empty:
                st.plotly_chart(
                    build_candlestick_figure(ohlc_df, details["name"]),
                    width="stretch",
                    config=PLOTLY_MOBILE_CONFIG,
                )
            else:
                st.info("OHLC candlestick candles are unavailable for this range right now — showing Price Line.")
                st.plotly_chart(
                    build_detail_price_figure(price_df, details["name"]),
                    width="stretch",
                    config=PLOTLY_MOBILE_CONFIG,
                )
        else:
            st.plotly_chart(
                build_detail_price_figure(price_df, details["name"]),
                width="stretch",
                config=PLOTLY_MOBILE_CONFIG,
            )

    # Key Stats Grid
    stats_cards = [
        {
            "title": "24h High / Low",
            "value": format_price_usd(details["high_24h"]),
            "badge_text": f"Low: {format_price_usd(details['low_24h'])}",
            "badge_tone": "neutral",
            "subtitle": f"1h: {details['change_1h']:+.2f}% · 7d: {details['change_7d']:+.2f}%",
        },
        {
            "title": "All-Time High / Low",
            "value": format_price_usd(details["ath"]),
            "badge_text": f"ATL: {format_price_usd(details['atl'])}",
            "badge_tone": "neutral",
            "subtitle": f"Volatility ({range_key}): {vol_pct:.2f}%",
        },
        {
            "title": "Market Cap & Volume",
            "value": format_compact_usd(details["market_cap"]),
            "badge_text": f"24h Vol: {format_compact_usd(details['total_volume'])}",
            "badge_tone": "neutral",
            "subtitle": f"Rank #{details['market_cap_rank'] or '—'}",
        },
        {
            "title": "Supply Metrics",
            "value": format_supply(details["circulating_supply"], details["symbol"]),
            "badge_text": f"Max: {format_supply(details['max_supply'])}",
            "badge_tone": "neutral",
            "subtitle": f"Total: {format_supply(details['total_supply'])}",
        },
    ]
    st.markdown(render_kpi_grid_html(stats_cards), unsafe_allow_html=True)
    st.write("")

    # Quick Actions: Add Investment, Set Price Alert, Share
    act1, act2, act3 = st.columns(3)
    with act1:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">💼 Add Investment</p>', unsafe_allow_html=True)
            if guest:
                st.caption("Sign in to add holdings to your portfolio.")
            else:
                portfolios = list_user_portfolios(repo, user["user_id"])
                if not portfolios:
                    st.caption("Create a portfolio in the Portfolios tab first.")
                else:
                    p_map = {p["portfolio_id"]: p["name"] for p in portfolios}
                    picked_port = st.selectbox("Portfolio", list(p_map.keys()), format_func=lambda k: p_map[k], key="det_port")
                    qty = st.number_input("Quantity", min_value=0.0001, value=1.0, format="%.4f", key="det_qty")
                    buy_p = st.number_input("Buy Price (USD)", min_value=0.000001, value=float(details["current_price"] or 1.0), format="%.4f", key="det_buy")
                    if st.button("Save Investment", type="primary", width="stretch", key="det_add_inv"):
                        add_holding(
                            repo,
                            user["user_id"],
                            picked_port,
                            details["id"],
                            details["symbol"],
                            details["name"],
                            qty,
                            buy_p,
                            date.today().isoformat(),
                        )
                        st.success(f"Added {qty} {details['symbol']} to {p_map[picked_port]}!")

    with act2:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">🔔 Set Price Alert</p>', unsafe_allow_html=True)
            if guest:
                st.caption("Sign in to set custom price alerts.")
            else:
                cond = st.selectbox("Notify when price goes", ["above", "below"], key="det_alert_cond")
                target = st.number_input(
                    "Target Price (USD)",
                    min_value=0.000001,
                    value=float(details["current_price"] or 1.0) * (1.05 if cond == "above" else 0.95),
                    format="%.4f",
                    key="det_alert_target",
                )
                if st.button("Create Alert", width="stretch", key="det_add_alert"):
                    create_price_alert(
                        repo,
                        user["user_id"],
                        details["id"],
                        details["symbol"],
                        details["name"],
                        cond,
                        target,
                    )
                    st.success(f"Alert created: {details['symbol']} {cond} {format_usd(target)}")

    with act3:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">🔗 Share Details</p>', unsafe_allow_html=True)
            share_text = (
                f"{details['name']} ({details['symbol']}): {format_price_usd(details['current_price'])} "
                f"({details['change_24h']:+.2f}% 24h) | MCap: {format_compact_usd(details['market_cap'])} "
                f"— Observed on CryptoLens"
            )
            st.code(share_text, language=None)
            st.caption(f"Direct coin link parameter: `?coin={details['id']}`")

    # About, Blockchain Info & Related News
    ab1, ab2 = st.columns([1.3, 1])
    with ab1:
        with st.container(border=True):
            st.markdown(f'<p class="cl-card-title">About {details["name"]}</p>', unsafe_allow_html=True)
            st.write(details["description"])
            st.markdown(
                f"**Genesis Date:** {details['genesis_date']} · **Algorithm:** {details['hashing_algorithm']}"
            )
            if details.get("homepage"):
                st.markdown(f"🌐 Official Website: [{details['homepage']}]({details['homepage']})")
            if details.get("explorers"):
                exp_links = " · ".join(f"[Explorer {i+1}]({u})" for i, u in enumerate(details["explorers"]))
                st.markdown(f"⛓️ Blockchain Explorers: {exp_links}")

    with ab2:
        with st.container(border=True):
            st.markdown(f'<p class="cl-card-title">📰 {details["symbol"]} Related News</p>', unsafe_allow_html=True)
            news = fetch_crypto_news(coin_symbol=details["symbol"], limit=4)
            for art in news:
                st.markdown(
                    f"- **[{art['title']}]({art['url']})**  \n"
                    f"<span style='font-size:0.78rem;opacity:0.7;'>{art['source']} · {art['published_at']}</span>",
                    unsafe_allow_html=True,
                )
