"""Home Dashboard view with portfolio summary, global stats, gainers/losers, trending, and news."""

from __future__ import annotations

import streamlit as st

from src.database import MarketRepository
from src.market_api import (
    fetch_coin_chart_and_ohlc,
    fetch_crypto_news,
    fetch_global_market_stats,
    fetch_market_coins,
    fetch_trending_coins,
)
from src.portfolio import (
    evaluate_holdings,
    evaluate_user_alerts,
    list_holdings,
    list_recently_viewed,
)
from src.ui_charts import render_kpi_grid_html
from src.views.helpers import (
    PLOTLY_MOBILE_CONFIG,
    build_market_overview_figure,
    build_portfolio_performance_figure,
    format_compact_usd,
    format_price_usd,
    is_guest,
    navigate_to,
    pct_span,
)


def render_home_view(repo: MarketRepository) -> None:
    user = st.session_state.get("user")
    guest = is_guest()

    if guest:
        st.markdown("### Welcome to CryptoLens")
        st.caption(
            "Exploring in **Guest Mode** · Sign in anytime to save portfolios, watchlists, and price alerts."
        )
    else:
        badge = "Admin" if user["role"] == "admin" else ("Verified" if user["is_verified"] else "Unverified")
        st.markdown(f"### Welcome back, {user['full_name']} (`{badge}`)")
        st.caption(f"Signed in as **@{user['username']}** · Track investments & market cycles.")

    # Quick Access Buttons
    q1, q2, q3, q4 = st.columns(4)
    if q1.button("🌐 Market Explorer", width="stretch"):
        navigate_to("Market")
    if q2.button("💼 Portfolios & Reports", width="stretch"):
        navigate_to("Portfolio")
    if q3.button("⚖️ Coinbase Compare", width="stretch"):
        navigate_to("Coinbase Compare")
    if q4.button("👤 Account & Alerts", width="stretch"):
        navigate_to("Account" if not guest else "Portfolio")

    with st.spinner("Refreshing live market overview..."):
        global_stats = fetch_global_market_stats()
        market_coins, market_source, updated_at = fetch_market_coins(page=1, per_page=50)
        trending = fetch_trending_coins()
        news = fetch_crypto_news(limit=6)

    coins_by_id = {c["id"]: c for c in market_coins}

    # Evaluate live price alerts for signed-in users
    if not guest:
        triggered = evaluate_user_alerts(repo, user["user_id"], coins_by_id)
        for t in triggered:
            st.warning(
                f"🔔 **Price Alert Triggered:** {t['coin_name']} ({t['coin_symbol']}) "
                f"went {t['condition']} ${t['target_price_usd']:,.2f} "
                f"(live price: {format_price_usd(t['triggered_price_usd'])})."
            )

    # Global Market Strip
    st.markdown(
        f"""
        <div class="source-strip">
          <span><strong>Global Market Cap:</strong> {format_compact_usd(global_stats['total_market_cap_usd'])} ({global_stats['market_cap_change_24h_pct']:+.2f}%)</span>
          <span><strong>24h Volume:</strong> {format_compact_usd(global_stats['total_volume_24h_usd'])}</span>
          <span><strong>BTC Dominance:</strong> {global_stats['btc_dominance']:.1f}%</span>
          <span><strong>ETH Dominance:</strong> {global_stats['eth_dominance']:.1f}%</span>
          <span><strong>Updated:</strong> {updated_at} ({market_source})</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Portfolio KPIs (for registered users) or Market Snapshot KPIs (for guests)
    eval_df = None
    if not guest:
        holdings = list_holdings(repo, user["user_id"])
        eval_df, p_sum = evaluate_holdings(holdings, coins_by_id)

        tot_pnl = p_sum["total_pnl_usd"]
        day_pnl = p_sum["daily_pnl_usd"]
        ret_pct = p_sum["overall_return_pct"]

        cards = [
            {
                "title": "Total Invested",
                "value": format_price_usd(p_sum["total_invested_usd"]),
                "badge_text": f"{p_sum['unique_coins']} Invested Coins",
                "badge_tone": "neutral",
                "subtitle": "Across all your portfolios",
            },
            {
                "title": "Current Portfolio Value",
                "value": format_price_usd(p_sum["current_value_usd"]),
                "badge_text": f"Return: {ret_pct:+.2f}%",
                "badge_tone": "pos" if ret_pct >= 0 else "neg",
                "subtitle": "Live valuation in USD",
            },
            {
                "title": "Total Profit & Loss",
                "value": f"{'+' if tot_pnl >= 0 else '-'}{format_price_usd(abs(tot_pnl))}",
                "badge_text": f"{'▲' if tot_pnl >= 0 else '▼'} {ret_pct:+.2f}%",
                "badge_tone": "pos" if tot_pnl >= 0 else "neg",
                "subtitle": "Unrealized net return",
            },
            {
                "title": "Today's Est. P&L",
                "value": f"{'+' if day_pnl >= 0 else '-'}{format_price_usd(abs(day_pnl))}",
                "badge_text": "24h Market Move",
                "badge_tone": "pos" if day_pnl >= 0 else "neg",
                "subtitle": "Based on 24h % changes",
            },
        ]
        st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)
    else:
        btc = coins_by_id.get("bitcoin", {})
        eth = coins_by_id.get("ethereum", {})
        sol = coins_by_id.get("solana", {})
        cards = [
            {
                "title": "Global Market Cap",
                "value": format_compact_usd(global_stats["total_market_cap_usd"]),
                "badge_text": f"{global_stats['market_cap_change_24h_pct']:+.2f}% (24h)",
                "badge_tone": "pos" if global_stats["market_cap_change_24h_pct"] >= 0 else "neg",
                "subtitle": f"{global_stats['active_cryptocurrencies']:,} active coins",
            },
            {
                "title": "Bitcoin (BTC)",
                "value": format_price_usd(btc.get("current_price")),
                "badge_text": f"{float(btc.get('price_change_percentage_24h_in_currency') or 0):+.2f}% (24h)",
                "badge_tone": "pos" if float(btc.get("price_change_percentage_24h_in_currency") or 0) >= 0 else "neg",
                "subtitle": f"Dominance: {global_stats['btc_dominance']:.1f}%",
            },
            {
                "title": "Ethereum (ETH)",
                "value": format_price_usd(eth.get("current_price")),
                "badge_text": f"{float(eth.get('price_change_percentage_24h_in_currency') or 0):+.2f}% (24h)",
                "badge_tone": "pos" if float(eth.get("price_change_percentage_24h_in_currency") or 0) >= 0 else "neg",
                "subtitle": f"Dominance: {global_stats['eth_dominance']:.1f}%",
            },
            {
                "title": "Solana (SOL)",
                "value": format_price_usd(sol.get("current_price")),
                "badge_text": f"{float(sol.get('price_change_percentage_24h_in_currency') or 0):+.2f}% (24h)",
                "badge_tone": "pos" if float(sol.get("price_change_percentage_24h_in_currency") or 0) >= 0 else "neg",
                "subtitle": "Sign in to track your portfolio",
            },
        ]
        st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)

    st.write("")

    # Portfolio Performance Graph & Market Overview Chart
    c_left, c_right = st.columns(2)
    with c_left:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">Portfolio Performance (30 Days)</p>', unsafe_allow_html=True)
            if not guest and eval_df is not None and not eval_df.empty:
                fig_perf = build_portfolio_performance_figure(eval_df, fetch_coin_chart_and_ohlc)
                if fig_perf.data:
                    st.plotly_chart(fig_perf, width="stretch", config=PLOTLY_MOBILE_CONFIG)
                else:
                    st.info("Historical performance chart unavailable right now.")
            else:
                st.info(
                    "Add investments to a portfolio (or sign in from Guest mode) to track your 30-day portfolio performance graph."
                )
                if st.button("Open Portfolio Manager", key="home_open_port"):
                    navigate_to("Portfolio")

    with c_right:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">Top 10 Market 24h Overview</p>', unsafe_allow_html=True)
            st.plotly_chart(
                build_market_overview_figure(market_coins),
                width="stretch",
                config=PLOTLY_MOBILE_CONFIG,
            )

    # Top Gainers, Top Losers, Trending & Recently Viewed
    sorted_24h = sorted(
        market_coins,
        key=lambda x: float(x.get("price_change_percentage_24h_in_currency") or 0.0),
        reverse=True,
    )
    gainers = sorted_24h[:5]
    losers = list(reversed(sorted_24h[-5:]))

    g_col, l_col, t_col = st.columns(3)
    with g_col:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">📈 Top Gainers (24h)</p>', unsafe_allow_html=True)
            for c in gainers:
                chg = float(c.get("price_change_percentage_24h_in_currency") or 0)
                r1, r2 = st.columns([2.2, 1])
                r1.markdown(
                    f"**{c['name']}** ({str(c['symbol']).upper()}) · {format_price_usd(c['current_price'])} "
                    f"{pct_span(chg)}",
                    unsafe_allow_html=True,
                )
                if r2.button("View", key=f"gain_{c['id']}", width="stretch"):
                    navigate_to("Details", coin_id=c["id"])

    with l_col:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">📉 Top Losers (24h)</p>', unsafe_allow_html=True)
            for c in losers:
                chg = float(c.get("price_change_percentage_24h_in_currency") or 0)
                r1, r2 = st.columns([2.2, 1])
                r1.markdown(
                    f"**{c['name']}** ({str(c['symbol']).upper()}) · {format_price_usd(c['current_price'])} "
                    f"{pct_span(chg)}",
                    unsafe_allow_html=True,
                )
                if r2.button("View", key=f"lose_{c['id']}", width="stretch"):
                    navigate_to("Details", coin_id=c["id"])

    with t_col:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">🔥 Trending Coins</p>', unsafe_allow_html=True)
            for t in trending[:5]:
                r1, r2 = st.columns([2.2, 1])
                rank_str = f"#{t['market_cap_rank']}" if t.get("market_cap_rank") else ""
                r1.markdown(f"**{t['name']}** ({t['symbol']}) {rank_str}")
                if t.get("id") and r2.button("View", key=f"trend_{t['id']}", width="stretch"):
                    navigate_to("Details", coin_id=t["id"])

    # Recently Viewed & Latest News
    rv_col, news_col = st.columns([1, 1.7])
    with rv_col:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">🕒 Recently Viewed</p>', unsafe_allow_html=True)
            if not guest:
                recent = list_recently_viewed(repo, user["user_id"], limit=5)
            else:
                recent = st.session_state.get("guest_recent", [])
            if not recent:
                st.caption("Click any coin in Market Explorer to inspect details and build your history.")
            else:
                for item in recent:
                    r1, r2 = st.columns([2.2, 1])
                    r1.markdown(f"**{item['coin_name']}** ({item['coin_symbol']})")
                    if r2.button("Open", key=f"rv_{item['coin_id']}", width="stretch"):
                        navigate_to("Details", coin_id=item["coin_id"])

    with news_col:
        with st.container(border=True):
            st.markdown('<p class="cl-card-title">📰 Latest Cryptocurrency News</p>', unsafe_allow_html=True)
            for art in news[:5]:
                st.markdown(
                    f"- **[{art['title']}]({art['url']})**  \n"
                    f"<span style='font-size:0.78rem;opacity:0.7;'>{art['source']} · {art['published_at']}</span>",
                    unsafe_allow_html=True,
                )
