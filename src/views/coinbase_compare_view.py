"""Preserved Coinbase Exchange historical dashboard (BTC, ETH, SOL, 7D/30D/90D, MA, coin-unit volume)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics import (
    build_comparison_dataframe,
    format_units,
    format_usd,
    inspect_date_row,
    prepare_period_dataframe,
    summarize_coin_metrics,
)
from src.coinbase_client import CoinbaseAPIError
from src.config import COINS, DATA_SOURCE_NAME, DEFAULT_PERIOD, PERIOD_OPTIONS
from src.database import DatabaseError, MarketRepository
from src.ui_charts import (
    build_comparison_figure,
    build_price_ma_figure,
    build_volume_figure,
    format_sync_timestamp,
    render_comparison_cards_html,
    render_kpi_grid_html,
)
from src.views.helpers import PLOTLY_MOBILE_CONFIG


def render_coinbase_compare_view(repo: MarketRepository) -> None:
    h1, h2 = st.columns([3, 1])
    with h1:
        st.markdown("### ⚖️ Coinbase Exchange Historical & Side-by-Side Comparison")
        st.caption(
            "Stored daily OHLCV candles for Bitcoin, Ethereum, and Solana with 7-day moving averages, coin-unit trading volume, and date inspection."
        )
    with h2:
        force_sync = st.button("↻ Sync Coinbase Data", width="stretch", key="cb_sync_btn")

    try:
        with st.spinner("Loading Coinbase Exchange historical data from database..."):
            _, sync_warnings = repo.sync_all_coins(force=force_sync)
    except (CoinbaseAPIError, DatabaseError) as exc:
        st.error(f"Could not load Coinbase Exchange data: {exc}")
        if st.button("Retry Sync", key="cb_retry_btn"):
            st.rerun()
        return

    for warn in sync_warnings:
        st.warning(warn)

    ctrl1, ctrl2 = st.columns([1.4, 1.2])
    coin_symbols = list(COINS.keys())
    with ctrl1:
        selected_symbol = st.selectbox(
            "Select Coin",
            options=coin_symbols,
            format_func=lambda s: f"{COINS[s]['name']} ({s})",
            key="cb_coin_select",
        )
    with ctrl2:
        period_days = st.segmented_control(
            "Time Period",
            options=PERIOD_OPTIONS,
            default=DEFAULT_PERIOD,
            format_func=lambda d: f"{d} Days",
            key="cb_period_select",
        ) or DEFAULT_PERIOD

    coin_meta = COINS[selected_symbol]
    raw_df = repo.get_coin_history(coin_meta["product_id"])
    window_df = prepare_period_dataframe(raw_df, period_days=period_days)
    summary = summarize_coin_metrics(window_df, coin_symbol=selected_symbol)

    st.markdown(
        f"""
        <div class="source-strip">
          <span><strong>Source:</strong> {DATA_SOURCE_NAME} (<code>{coin_meta['product_id']}</code>)</span>
          <span><strong>Latest Candle:</strong> {summary['end_date'].strftime('%b %d, %Y')}</span>
          <span><strong>Synced:</strong> {format_sync_timestamp(summary['fetched_at'])}</span>
          <span><strong>Storage:</strong> {repo.backend_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 4 KPIs in responsive 4-col / 2x2 mobile grid
    pct = summary["period_change_pct"]
    delta_usd = summary["period_change_usd"]
    is_up = pct >= 0
    ma_diff_pct = (
        (summary["latest_close_usd"] - summary["latest_ma_7d_usd"]) / summary["latest_ma_7d_usd"]
    ) * 100.0
    above_ma = ma_diff_pct >= 0
    avg_vol = summary["avg_volume_units"]
    latest_vol = summary["latest_volume_units"]
    vol_diff_pct = ((latest_vol - avg_vol) / avg_vol) * 100.0 if avg_vol > 0 else 0.0
    vol_above = vol_diff_pct >= 0

    kpi_cards = [
        {
            "title": f"Closing Price ({selected_symbol})",
            "value": format_usd(summary["latest_close_usd"]),
            "badge_text": f"Close on {summary['end_date'].strftime('%b %d, %Y')}",
            "badge_tone": "neutral",
            "subtitle": f"{period_days}D Range: {format_usd(summary['period_low_usd'])} – {format_usd(summary['period_high_usd'])}",
        },
        {
            "title": f"{period_days}-Day Price Change",
            "value": f"{pct:+.2f}%",
            "badge_text": f"{'▲' if is_up else '▼'} {'+' if delta_usd >= 0 else '-'}{format_usd(abs(delta_usd))}",
            "badge_tone": "pos" if is_up else "neg",
            "subtitle": f"Since {summary['start_date'].strftime('%b %d, %Y')}",
        },
        {
            "title": "7-Day Moving Average",
            "value": format_usd(summary["latest_ma_7d_usd"]),
            "badge_text": f"{'▲' if above_ma else '▼'} Close {ma_diff_pct:+.2f}% ({'Above' if above_ma else 'Below'} 7D MA)",
            "badge_tone": "pos" if above_ma else "neg",
            "subtitle": "Smoothed 7-day average close",
        },
        {
            "title": f"Daily Volume ({selected_symbol})",
            "value": format_units(latest_vol, selected_symbol),
            "badge_text": f"{'▲' if vol_above else '▼'} {vol_diff_pct:+.1f}% vs {period_days}D Avg",
            "badge_tone": "pos" if vol_above else "neg",
            "subtitle": f"{period_days}D Avg: {format_units(avg_vol, selected_symbol)}",
        },
    ]
    st.markdown(render_kpi_grid_html(kpi_cards), unsafe_allow_html=True)
    st.write("")

    chart_left, chart_right = st.columns(2)
    with chart_left:
        with st.container(border=True):
            st.markdown(
                f'<p class="cl-card-title">{coin_meta["name"]} ({selected_symbol}) — Price & 7-Day MA</p>'
                f'<p class="cl-card-desc">Daily closing price (USD) compared with its 7-day moving average.</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_price_ma_figure(window_df, coin_meta),
                width="stretch",
                config=PLOTLY_MOBILE_CONFIG,
            )

    with chart_right:
        with st.container(border=True):
            st.markdown(
                f'<p class="cl-card-title">{selected_symbol} Daily Volume vs. {period_days}-Day Average</p>'
                f'<p class="cl-card-desc">Measured in {selected_symbol} units; purple bars exceed the average.</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_volume_figure(window_df, selected_symbol, avg_vol),
                width="stretch",
                config=PLOTLY_MOBILE_CONFIG,
            )

    # Individual Date Inspector
    with st.container(border=True):
        st.markdown(
            '<p class="cl-card-title">Inspect an Individual Date</p>'
            f'<p class="cl-card-desc">Tap any date to inspect exact {selected_symbol} USD prices and {selected_symbol} trading volume.</p>',
            unsafe_allow_html=True,
        )
        available_dates = list(window_df["trade_date"])
        picked_date = st.selectbox(
            "Choose a date",
            options=list(reversed(available_dates)),
            format_func=lambda d: d.strftime("%b %d, %Y (%Y-%m-%d)"),
            label_visibility="collapsed",
            key="cb_date_pick",
        )
        inspected = inspect_date_row(window_df, picked_date)
        if inspected:
            d_ret = inspected["daily_return_pct"]
            d_ret_str = f"{d_ret:+.2f}%" if d_ret is not None else "N/A"
            from_start = inspected["pct_from_start"]
            d_vol = inspected["volume_units"]
            d_vol_vs_avg = ((d_vol - avg_vol) / avg_vol) * 100.0 if avg_vol > 0 else 0.0

            date_cards = [
                {
                    "title": "Closing Price (USD)",
                    "value": format_usd(inspected["close_usd"]),
                    "badge_text": f"Open: {format_usd(inspected['open_usd'])}",
                    "badge_tone": "neutral",
                    "subtitle": f"Range: {format_usd(inspected['low_usd'])} – {format_usd(inspected['high_usd'])}",
                },
                {
                    "title": "7-Day Moving Average",
                    "value": format_usd(inspected["ma_7d"]),
                    "badge_text": f"Date: {inspected['trade_date'].strftime('%b %d')}",
                    "badge_tone": "neutral",
                    "subtitle": "7-day rolling close average",
                },
                {
                    "title": "Daily Return",
                    "value": d_ret_str,
                    "badge_text": f"{from_start:+.2f}% since {summary['start_date'].strftime('%b %d')}",
                    "badge_tone": "pos" if from_start >= 0 else "neg",
                    "subtitle": "Day-over-day & period return",
                },
                {
                    "title": f"Trading Volume ({selected_symbol})",
                    "value": format_units(d_vol, selected_symbol),
                    "badge_text": f"{d_vol_vs_avg:+.1f}% vs {period_days}D Avg",
                    "badge_tone": "pos" if d_vol_vs_avg >= 0 else "neg",
                    "subtitle": f"Units of {selected_symbol} traded",
                },
            ]
            st.markdown(render_kpi_grid_html(date_cards), unsafe_allow_html=True)

        with st.expander(f"View Full {period_days}-Day Historical Table ({selected_symbol})"):
            table_df = window_df[
                ["trade_date", "open_usd", "high_usd", "low_usd", "close_usd", "ma_7d", "volume_units"]
            ].sort_values("trade_date", ascending=False)
            table_df = table_df.rename(
                columns={
                    "trade_date": "Date",
                    "open_usd": "Open (USD)",
                    "high_usd": "High (USD)",
                    "low_usd": "Low (USD)",
                    "close_usd": "Close (USD)",
                    "ma_7d": "7-Day MA (USD)",
                    "volume_units": f"Volume ({selected_symbol})",
                }
            )
            st.dataframe(table_df, width="stretch", hide_index=True)

    # Side-by-Side Comparison
    with st.container(border=True):
        st.markdown(
            '<p class="cl-card-title">Side-by-Side Coin Comparison</p>'
            '<p class="cl-card-desc">Both coins start at 0.00% on the same start date so relative performance is easy to compare.</p>',
            unsafe_allow_html=True,
        )
        cmp_c1, cmp_c2 = st.columns(2)
        with cmp_c1:
            cmp_a = st.selectbox(
                "Coin A",
                options=coin_symbols,
                index=coin_symbols.index(selected_symbol),
                format_func=lambda s: f"{COINS[s]['name']} ({s})",
                key="cb_cmp_a",
            )
        with cmp_c2:
            default_b = "ETH" if cmp_a != "ETH" else "BTC"
            cmp_b = st.selectbox(
                "Coin B",
                options=coin_symbols,
                index=coin_symbols.index(default_b),
                format_func=lambda s: f"{COINS[s]['name']} ({s})",
                key="cb_cmp_b",
            )

        df_a = repo.get_coin_history(COINS[cmp_a]["product_id"])
        df_b = repo.get_coin_history(COINS[cmp_b]["product_id"])
        merged_cmp, cmp_summary = build_comparison_dataframe(df_a, df_b, cmp_a, cmp_b, period_days)

        win_a = prepare_period_dataframe(df_a, period_days)
        win_b = prepare_period_dataframe(df_b, period_days)
        sum_a = summarize_coin_metrics(win_a, cmp_a)
        sum_b = summarize_coin_metrics(win_b, cmp_b)

        spread = cmp_summary["spread_pp"]
        if cmp_a == cmp_b or abs(spread) < 0.01:
            takeaway = f"{cmp_a} and {cmp_b} moved identically ({cmp_summary['final_pct_a']:+.2f}%) from {cmp_summary['start_date']} to {cmp_summary['end_date']}."
        else:
            leader = cmp_a if spread > 0 else cmp_b
            trailer = cmp_b if spread > 0 else cmp_a
            takeaway = (
                f"<strong>{COINS[leader]['name']} ({leader})</strong> outperformed "
                f"<strong>{COINS[trailer]['name']} ({trailer})</strong> by "
                f"<strong>+{abs(spread):.2f} percentage points</strong> between "
                f"{cmp_summary['start_date'].strftime('%b %d, %Y')} and {cmp_summary['end_date'].strftime('%b %d, %Y')}."
            )
        st.markdown(f'<div class="cl-takeaway">{takeaway}</div>', unsafe_allow_html=True)

        # Mobile-friendly side-by-side comparison cards (zero horizontal scroll!)
        st.markdown(
            render_comparison_cards_html(
                coin_a_data={
                    "name": f"{COINS[cmp_a]['name']} ({cmp_a})",
                    "change_pct": f"{cmp_summary['final_pct_a']:+.2f}%",
                    "is_up": cmp_summary["final_pct_a"] >= 0,
                    "close_usd": format_usd(sum_a["latest_close_usd"]),
                    "ma_7d_usd": format_usd(sum_a["latest_ma_7d_usd"]),
                    "volatility": f"{sum_a['volatility_pct']:.2f}%",
                    "volume_units": format_units(sum_a["latest_volume_units"], cmp_a),
                },
                coin_b_data={
                    "name": f"{COINS[cmp_b]['name']} ({cmp_b})",
                    "change_pct": f"{cmp_summary['final_pct_b']:+.2f}%",
                    "is_up": cmp_summary["final_pct_b"] >= 0,
                    "close_usd": format_usd(sum_b["latest_close_usd"]),
                    "ma_7d_usd": format_usd(sum_b["latest_ma_7d_usd"]),
                    "volatility": f"{sum_b['volatility_pct']:.2f}%",
                    "volume_units": format_units(sum_b["latest_volume_units"], cmp_b),
                },
                period_days=period_days,
            ),
            unsafe_allow_html=True,
        )

        st.plotly_chart(
            build_comparison_figure(merged_cmp, COINS[cmp_a], COINS[cmp_b]),
            width="stretch",
            config=PLOTLY_MOBILE_CONFIG,
        )
