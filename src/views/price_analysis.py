"""Section 2: Price Analysis — How has the cryptocurrency price changed?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_price_analysis, format_usd
from src.ui_charts import PLOTLY_CONFIG, build_price_chart, render_kpi_grid_html
from src.views.helpers import (
    load_coin_history_or_error,
    render_coin_and_period_controls,
    render_source_strip,
)


def render_price_analysis() -> None:
    st.markdown('<h2 class="cl-sec-title">Price Analysis</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">How has the cryptocurrency price changed?</p>',
        unsafe_allow_html=True,
    )

    coin, period_days = render_coin_and_period_controls("price")
    payload = load_coin_history_or_error(coin["id"])
    if not payload:
        return

    try:
        res = compute_price_analysis(payload["df"], period_days)
    except ValueError as exc:
        st.error(str(exc))
        return

    render_source_strip(
        payload["source"],
        payload["updated_at"],
        f"{res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
    )

    pct = res["percentage_change"]
    delta_usd = res["price_change_usd"]
    is_up = pct >= 0
    arrow = "▲" if is_up else "▼"
    sign = "+" if delta_usd >= 0 else "-"

    cards = [
        {
            "title": "Current Price",
            "value": format_usd(res["current_price"]),
            "badge_text": f"As of {res['end_date'].strftime('%b %d, %Y')}",
            "badge_tone": "neutral",
            "subtitle": f"{coin['name']} ({coin['symbol']})",
        },
        {
            "title": f"{period_days}-Day Percentage Change",
            "value": f"{pct:+.2f}%",
            "badge_text": f"{arrow} {sign}{format_usd(abs(delta_usd))}",
            "badge_tone": "pos" if is_up else "neg",
            "subtitle": f"From {format_usd(res['starting_price'])} on {res['start_date'].strftime('%b %d')}",
        },
        {
            "title": f"{period_days}-Day High",
            "value": format_usd(res["highest_price"]),
            "badge_text": "Period Peak",
            "badge_tone": "pos",
            "subtitle": "Highest closing price in period",
        },
        {
            "title": f"{period_days}-Day Low",
            "value": format_usd(res["lowest_price"]),
            "badge_text": "Period Floor",
            "badge_tone": "neg",
            "subtitle": "Lowest closing price in period",
        },
    ]
    st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)
    st.write("")

    with st.container(border=True):
        st.markdown(
            f'<p class="cl-card-title">{coin["name"]} ({coin["symbol"]}) — {period_days}-Day Historical Price</p>'
            f'<p class="cl-card-desc">Starting Price: {format_usd(res["starting_price"])} → Current Price: {format_usd(res["current_price"])} ({pct:+.2f}%)</p>',
            unsafe_allow_html=True,
        )
        fig = build_price_chart(res["series_df"], coin["name"], is_up)
        st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
