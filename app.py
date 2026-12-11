"""CryptoLens — Understand cryptocurrency market behavior.

Mobile-friendly Streamlit dashboard backed by Render PostgreSQL (with local SQLite fallback)
collecting daily historical prices and trading volumes from Coinbase Exchange.
"""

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
    render_kpi_card_html,
)

st.set_page_config(
    page_title="CryptoLens — Understand cryptocurrency market behavior",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# High-clarity responsive styling (respects Streamlit's top toolbar height)
st.markdown(
    """
    <style>
      .block-container {
        padding-top: 3.4rem;
        padding-bottom: 2.5rem;
        max-width: 1180px;
      }
      .obs-banner {
        display: flex;
        align-items: center;
        gap: 0.6rem;
        background: rgba(79, 70, 229, 0.08);
        border: 1px solid rgba(79, 70, 229, 0.28);
        border-radius: 10px;
        padding: 0.7rem 0.95rem;
        font-size: 0.88rem;
        line-height: 1.4;
        margin-bottom: 1rem;
      }
      .obs-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #4f46e5;
        flex-shrink: 0;
      }
      .source-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1.4rem;
        font-size: 0.84rem;
        padding: 0.55rem 0.85rem;
        border-radius: 10px;
        background: rgba(148, 163, 184, 0.10);
        border: 1px solid rgba(148, 163, 184, 0.22);
        margin-top: 0.25rem;
        margin-bottom: 1rem;
      }
      .cl-kpi-card {
        border: 1px solid rgba(148, 163, 184, 0.25);
        background: rgba(148, 163, 184, 0.05);
        border-radius: 12px;
        padding: 0.9rem 1rem;
        height: 100%;
      }
      .cl-kpi-title {
        font-size: 0.82rem;
        font-weight: 600;
        opacity: 0.78;
        margin-bottom: 0.35rem;
      }
      .cl-kpi-value {
        font-size: 1.75rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        line-height: 1.15;
        margin-bottom: 0.45rem;
      }
      .cl-kpi-badge {
        display: inline-block;
        font-size: 0.78rem;
        font-weight: 700;
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        margin-bottom: 0.35rem;
      }
      .cl-badge-pos {
        background: rgba(5, 150, 105, 0.14);
        color: #059669;
      }
      .cl-badge-neg {
        background: rgba(225, 29, 72, 0.14);
        color: #e11d48;
      }
      .cl-badge-neutral {
        background: rgba(100, 116, 139, 0.14);
        color: #475569;
      }
      .cl-kpi-sub {
        font-size: 0.78rem;
        opacity: 0.72;
      }
      .cl-card-title {
        font-size: 1.08rem;
        font-weight: 700;
        margin: 0 0 0.15rem 0;
      }
      .cl-card-desc {
        font-size: 0.83rem;
        opacity: 0.75;
        margin: 0 0 0.4rem 0;
      }
      .cl-takeaway {
        background: rgba(79, 70, 229, 0.07);
        border-left: 3px solid #4f46e5;
        padding: 0.55rem 0.8rem;
        border-radius: 0 8px 8px 0;
        font-size: 0.86rem;
        margin: 0.5rem 0 0.75rem 0;
      }
      @media (max-width: 640px) {
        .block-container {
          padding-top: 3.1rem;
          padding-left: 0.9rem;
          padding-right: 0.9rem;
        }
        .cl-kpi-value {
          font-size: 1.45rem;
        }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_repository() -> MarketRepository:
    return MarketRepository()


def main() -> None:
    st.markdown(
        '<div class="obs-banner">'
        '<span class="obs-dot"></span>'
        "<span><strong>Market Observation Only:</strong> CryptoLens helps users explore "
        "historical cryptocurrency behavior for education and observation — not financial or investment advice.</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    header_col, action_col = st.columns([3.2, 1])
    with header_col:
        st.title("CryptoLens")
        st.caption("Understand cryptocurrency market behavior.")
    with action_col:
        st.write("")
        force_sync = st.button("↻ Sync Coinbase Data", width="stretch")

    repo = get_repository()

    # Sync / load stored historical market data
    try:
        with st.spinner("Loading historical market data from Coinbase Exchange & database..."):
            _, sync_warnings = repo.sync_all_coins(force=force_sync)
    except (CoinbaseAPIError, DatabaseError) as exc:
        st.error(f"Could not load market data: {exc}")
        if st.button("Retry Sync"):
            st.rerun()
        st.stop()

    for warn in sync_warnings:
        st.warning(warn)

    # Primary Controls
    ctrl1, ctrl2 = st.columns([1.4, 1.2])
    coin_symbols = list(COINS.keys())
    with ctrl1:
        selected_symbol = st.selectbox(
            "Select Coin",
            options=coin_symbols,
            format_func=lambda s: f"{COINS[s]['name']} ({s})",
        )
    with ctrl2:
        period_days = st.radio(
            "Time Period",
            options=PERIOD_OPTIONS,
            index=PERIOD_OPTIONS.index(DEFAULT_PERIOD),
            format_func=lambda d: f"{d} Days",
            horizontal=True,
        )

    coin_meta = COINS[selected_symbol]
    raw_df = repo.get_coin_history(coin_meta["product_id"])
    window_df = prepare_period_dataframe(raw_df, period_days=period_days)
    summary = summarize_coin_metrics(window_df, coin_symbol=selected_symbol)

    # Clean Data Source & Freshness Strip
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

    # 4 High-Clarity KPI Cards
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(
            render_kpi_card_html(
                title=f"Closing Price ({selected_symbol})",
                value=format_usd(summary["latest_close_usd"]),
                badge_text=f"Close on {summary['end_date'].strftime('%b %d, %Y')}",
                badge_tone="neutral",
                subtitle=(
                    f"{period_days}D Range: {format_usd(summary['period_low_usd'])} "
                    f"– {format_usd(summary['period_high_usd'])}"
                ),
            ),
            unsafe_allow_html=True,
        )

    with m2:
        pct = summary["period_change_pct"]
        delta_usd = summary["period_change_usd"]
        is_up = pct >= 0
        arrow = "▲" if is_up else "▼"
        sign = "+" if delta_usd >= 0 else "-"
        st.markdown(
            render_kpi_card_html(
                title=f"{period_days}-Day Price Change",
                value=f"{pct:+.2f}%",
                badge_text=f"{arrow} {sign}{format_usd(abs(delta_usd))}",
                badge_tone="pos" if is_up else "neg",
                subtitle=f"Since {summary['start_date'].strftime('%b %d, %Y')}",
            ),
            unsafe_allow_html=True,
        )

    with m3:
        ma_diff_pct = (
            (summary["latest_close_usd"] - summary["latest_ma_7d_usd"])
            / summary["latest_ma_7d_usd"]
        ) * 100.0
        above_ma = ma_diff_pct >= 0
        ma_arrow = "▲" if above_ma else "▼"
        ma_pos_label = "Above 7D MA" if above_ma else "Below 7D MA"
        st.markdown(
            render_kpi_card_html(
                title="7-Day Moving Average",
                value=format_usd(summary["latest_ma_7d_usd"]),
                badge_text=f"{ma_arrow} Close {ma_diff_pct:+.2f}% ({ma_pos_label})",
                badge_tone="pos" if above_ma else "neg",
                subtitle="Smoothed 7-day average closing price",
            ),
            unsafe_allow_html=True,
        )

    with m4:
        avg_vol = summary["avg_volume_units"]
        latest_vol = summary["latest_volume_units"]
        vol_diff_pct = ((latest_vol - avg_vol) / avg_vol) * 100.0 if avg_vol > 0 else 0.0
        vol_above = vol_diff_pct >= 0
        vol_arrow = "▲" if vol_above else "▼"
        st.markdown(
            render_kpi_card_html(
                title=f"Daily Volume ({selected_symbol})",
                value=format_units(latest_vol, selected_symbol),
                badge_text=f"{vol_arrow} {vol_diff_pct:+.1f}% vs {period_days}D Avg",
                badge_tone="pos" if vol_above else "neg",
                subtitle=f"{period_days}D Avg: {format_units(avg_vol, selected_symbol)}",
            ),
            unsafe_allow_html=True,
        )

    st.write("")

    # Aligned Side-by-Side Primary Charts inside bordered cards
    chart_left, chart_right = st.columns(2)
    with chart_left:
        with st.container(border=True):
            st.markdown(
                f'<p class="cl-card-title">{coin_meta["name"]} ({selected_symbol}) — Price & 7-Day MA</p>'
                f'<p class="cl-card-desc">Daily closing price (USD) compared with its smoothed 7-day moving average.</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_price_ma_figure(window_df, coin_meta),
                width="stretch",
            )

    with chart_right:
        with st.container(border=True):
            st.markdown(
                f'<p class="cl-card-title">{selected_symbol} Daily Volume vs. {period_days}-Day Average</p>'
                f'<p class="cl-card-desc">Trading activity measured in {selected_symbol} units; purple bars exceed the average.</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_volume_figure(window_df, selected_symbol, summary["avg_volume_units"]),
                width="stretch",
            )

    # Inspect Individual Date Card
    with st.container(border=True):
        st.markdown(
            '<p class="cl-card-title">Inspect an Individual Date</p>'
            f'<p class="cl-card-desc">Select any date to read exact {selected_symbol} USD prices and {selected_symbol} trading volume.</p>',
            unsafe_allow_html=True,
        )
        available_dates = list(window_df["trade_date"])
        picked_date = st.selectbox(
            "Choose a date",
            options=list(reversed(available_dates)),
            format_func=lambda d: d.strftime("%b %d, %Y (%Y-%m-%d)"),
            label_visibility="collapsed",
        )
        inspected = inspect_date_row(window_df, picked_date)
        if inspected:
            d1, d2, d3, d4 = st.columns(4)
            with d1:
                st.markdown(
                    render_kpi_card_html(
                        title="Closing Price (USD)",
                        value=format_usd(inspected["close_usd"]),
                        badge_text=f"Open: {format_usd(inspected['open_usd'])}",
                        badge_tone="neutral",
                        subtitle=f"Range: {format_usd(inspected['low_usd'])} – {format_usd(inspected['high_usd'])}",
                    ),
                    unsafe_allow_html=True,
                )
            with d2:
                st.markdown(
                    render_kpi_card_html(
                        title="7-Day Moving Average",
                        value=format_usd(inspected["ma_7d"]),
                        badge_text=f"Date: {inspected['trade_date'].strftime('%b %d')}",
                        badge_tone="neutral",
                        subtitle="7-day rolling close average",
                    ),
                    unsafe_allow_html=True,
                )
            with d3:
                d_ret = inspected["daily_return_pct"]
                d_ret_str = f"{d_ret:+.2f}%" if d_ret is not None else "N/A"
                from_start = inspected["pct_from_start"]
                st.markdown(
                    render_kpi_card_html(
                        title="Daily Return",
                        value=d_ret_str,
                        badge_text=f"{from_start:+.2f}% since {summary['start_date'].strftime('%b %d')}",
                        badge_tone="pos" if from_start >= 0 else "neg",
                        subtitle="Change from prior day & period start",
                    ),
                    unsafe_allow_html=True,
                )
            with d4:
                d_vol = inspected["volume_units"]
                d_vol_vs_avg = ((d_vol - avg_vol) / avg_vol) * 100.0 if avg_vol > 0 else 0.0
                st.markdown(
                    render_kpi_card_html(
                        title=f"Trading Volume ({selected_symbol})",
                        value=format_units(d_vol, selected_symbol),
                        badge_text=f"{d_vol_vs_avg:+.1f}% vs {period_days}D Avg",
                        badge_tone="pos" if d_vol_vs_avg >= 0 else "neg",
                        subtitle=f"Units of {selected_symbol} traded",
                    ),
                    unsafe_allow_html=True,
                )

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

    # Side-by-Side Comparison Card
    with st.container(border=True):
        st.markdown(
            '<p class="cl-card-title">Side-by-Side Coin Comparison</p>'
            '<p class="cl-card-desc">Both coins start at 0.00% on the exact same start date so relative performance is easy to compare across any price scale.</p>',
            unsafe_allow_html=True,
        )

        cmp_c1, cmp_c2 = st.columns(2)
        with cmp_c1:
            cmp_a = st.selectbox(
                "Coin A",
                options=coin_symbols,
                index=coin_symbols.index(selected_symbol),
                format_func=lambda s: f"{COINS[s]['name']} ({s})",
                key="cmp_coin_a",
            )
        with cmp_c2:
            default_b = "ETH" if cmp_a != "ETH" else "BTC"
            cmp_b = st.selectbox(
                "Coin B",
                options=coin_symbols,
                index=coin_symbols.index(default_b),
                format_func=lambda s: f"{COINS[s]['name']} ({s})",
                key="cmp_coin_b",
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

        side_table = pd.DataFrame(
            [
                {
                    "Coin": f"{COINS[cmp_a]['name']} ({cmp_a})",
                    "Closing Price (USD)": format_usd(sum_a["latest_close_usd"]),
                    f"{period_days}D Change": f"{cmp_summary['final_pct_a']:+.2f}%",
                    "7-Day MA (USD)": format_usd(sum_a["latest_ma_7d_usd"]),
                    "Daily Volatility": f"{sum_a['volatility_pct']:.2f}%",
                    "Latest Volume (Coin Units)": format_units(sum_a["latest_volume_units"], cmp_a),
                },
                {
                    "Coin": f"{COINS[cmp_b]['name']} ({cmp_b})",
                    "Closing Price (USD)": format_usd(sum_b["latest_close_usd"]),
                    f"{period_days}D Change": f"{cmp_summary['final_pct_b']:+.2f}%",
                    "7-Day MA (USD)": format_usd(sum_b["latest_ma_7d_usd"]),
                    "Daily Volatility": f"{sum_b['volatility_pct']:.2f}%",
                    "Latest Volume (Coin Units)": format_units(sum_b["latest_volume_units"], cmp_b),
                },
            ]
        )
        st.dataframe(side_table, width="stretch", hide_index=True)

        st.plotly_chart(
            build_comparison_figure(merged_cmp, COINS[cmp_a], COINS[cmp_b]),
            width="stretch",
        )

    st.caption(
        f"Data aligned from {cmp_summary['start_date']} to {cmp_summary['end_date']} · "
        f"Source: {DATA_SOURCE_NAME} · Stored in {repo.backend_label}. "
        "CryptoLens is strictly for market observation, not financial advice."
    )


if __name__ == "__main__":
    main()
