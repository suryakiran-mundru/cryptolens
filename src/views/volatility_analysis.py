"""Section 3: Volatility Analysis — How much has the cryptocurrency price fluctuated?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_volatility_analysis
from src.ui_charts import (
    PLOTLY_CONFIG,
    build_daily_returns_chart,
    build_fluctuation_chart,
    render_kpi_grid_html,
)
from src.views.helpers import (
    load_coin_history_or_error,
    render_coin_and_period_controls,
    render_source_strip,
)


def render_volatility_analysis() -> None:
    st.markdown('<h2 class="cl-sec-title">Volatility Analysis</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">How much has the cryptocurrency price fluctuated?</p>',
        unsafe_allow_html=True,
    )

    coin, period_days = render_coin_and_period_controls("vol")
    payload = load_coin_history_or_error(coin["id"])
    if not payload:
        return

    try:
        res = compute_volatility_analysis(payload["df"], period_days)
    except ValueError as exc:
        st.error(str(exc))
        return

    render_source_strip(
        payload["source"],
        payload["updated_at"],
        f"{res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
    )

    cards = [
        {
            "title": "Historical Volatility",
            "value": f"{res['volatility_pct']:.2f}%",
            "badge_text": res["level"],
            "badge_tone": res["tone"],
            "subtitle": "Standard deviation of daily returns",
        },
        {
            "title": "Largest Single-Day Gain",
            "value": f"{res['max_gain_day_pct']:+.2f}%",
            "badge_text": "Best Daily Move",
            "badge_tone": "pos",
            "subtitle": f"During the {period_days}-day window",
        },
        {
            "title": "Largest Single-Day Drop",
            "value": f"{res['max_drop_day_pct']:+.2f}%",
            "badge_text": "Sharpest Pullback",
            "badge_tone": "neg",
            "subtitle": f"During the {period_days}-day window",
        },
        {
            "title": "Interpretation",
            "value": res["level"].replace(" Volatility", ""),
            "badge_text": f"{coin['symbol']} ({period_days}D)",
            "badge_tone": res["tone"],
            "subtitle": res["explanation"],
        },
    ]
    st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="cl-callout">
          <strong>What this means:</strong> {res['explanation']}<br>
          <span class="cl-muted">Historical volatility is measured as the standard deviation of daily percentage returns.
          Low volatility means historical prices experienced relatively smaller fluctuations; high volatility means larger fluctuations.
          <strong>Historical volatility does not predict future performance.</strong></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown(
                f'<p class="cl-card-title">{coin["symbol"]} Daily Return Chart (%)</p>'
                '<p class="cl-card-desc">Day-to-day percentage gain (green) or loss (red).</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_daily_returns_chart(res["series_df"]),
                width="stretch",
                config=PLOTLY_CONFIG,
            )
    with c2:
        with st.container(border=True):
            st.markdown(
                f'<p class="cl-card-title">{coin["symbol"]} Price Fluctuation (% vs. Period Mean)</p>'
                '<p class="cl-card-desc">How far daily prices swung above or below the period average price.</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_fluctuation_chart(res["series_df"]),
                width="stretch",
                config=PLOTLY_CONFIG,
            )
