"""Section 4: Trading Volume Analysis — How active is cryptocurrency trading?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_volume_analysis, format_compact_usd
from src.ui_charts import PLOTLY_CONFIG, build_volume_chart, render_kpi_grid_html
from src.views.helpers import (
    load_coin_history_or_error,
    render_coin_and_period_controls,
    render_source_strip,
)


def render_volume_analysis() -> None:
    st.markdown('<h2 class="cl-sec-title">Volume Analysis</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">How active is cryptocurrency trading?</p>',
        unsafe_allow_html=True,
    )

    coin, period_days = render_coin_and_period_controls("volume")
    payload = load_coin_history_or_error(coin["id"])
    if not payload:
        return

    try:
        res = compute_volume_analysis(payload["df"], period_days)
    except ValueError as exc:
        st.error(str(exc))
        return

    render_source_strip(
        payload["source"],
        payload["updated_at"],
        f"{res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
    )

    vs_prev = res["vs_prev_7d_pct"]
    vs_avg = res["vs_period_avg_pct"]
    ratio = res["volume_ratio"]

    cards = [
        {
            "title": "Current Daily Volume",
            "value": format_compact_usd(res["current_volume"]),
            "badge_text": f"{'▲' if vs_avg >= 0 else '▼'} {vs_avg:+.1f}% vs {period_days}D Avg",
            "badge_tone": "pos" if vs_avg >= 0 else "neg",
            "subtitle": f"Latest day ({res['end_date'].strftime('%b %d, %Y')})",
        },
        {
            "title": f"{period_days}-Day Average Volume",
            "value": format_compact_usd(res["average_volume"]),
            "badge_text": "Period Baseline",
            "badge_tone": "neutral",
            "subtitle": f"Mean daily USD volume ({period_days}D)",
        },
        {
            "title": "Previous 7-Day Average",
            "value": format_compact_usd(res["previous_7d_avg"]),
            "badge_text": f"{'▲' if vs_prev >= 0 else '▼'} {vs_prev:+.1f}% Change",
            "badge_tone": "pos" if vs_prev >= 0 else "neg",
            "subtitle": "Current volume vs prior 7 days",
        },
        {
            "title": "Volume Ratio",
            "value": f"{ratio:.2f}x",
            "badge_text": "Current / Average",
            "badge_tone": "pos" if ratio >= 1.0 else "neg",
            "subtitle": "Values > 1.00x indicate heavier trading",
        },
    ]
    st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="cl-callout">
          <strong>Volume Activity Insight:</strong> {res['explanation']}<br>
          <span class="cl-muted">Formula: <code>Volume Ratio = Current Volume / Average Volume</code>.
          Compared with the previous 7-day average ({format_compact_usd(res['previous_7d_avg'])}),
          latest daily volume changed by <strong>{vs_prev:+.1f}%</strong>.</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown(
            f'<p class="cl-card-title">{coin["name"]} ({coin["symbol"]}) — {period_days}-Day Trading Volume</p>'
            '<p class="cl-card-desc">Blue bars highlight days when trading volume exceeded the period average.</p>',
            unsafe_allow_html=True,
        )
        fig = build_volume_chart(
            res["series_df"],
            average_volume=res["average_volume"],
            previous_7d_avg=res["previous_7d_avg"],
        )
        st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
