"""Section 3: Volatility Analysis — How much has the cryptocurrency price fluctuated?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_volatility_analysis, format_money
from src.market_api import compute_freshness_status
from src.ui_charts import (
    PLOTLY_CONFIG,
    build_daily_returns_chart,
    build_fluctuation_chart,
    render_kpi_grid_html,
)
from src.views.helpers import (
    get_active_currency,
    load_coin_history_or_error,
    load_live_market_snapshot,
    render_coin_and_period_controls,
    render_selected_coin_header,
    render_source_strip,
)


def render_volatility_analysis() -> None:
    st.markdown('<h2 class="cl-sec-title">Volatility Analysis</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">How much has the cryptocurrency price fluctuated?</p>',
        unsafe_allow_html=True,
    )

    coin, period_cfg = render_coin_and_period_controls("vol")
    currency = get_active_currency()

    payload = load_coin_history_or_error(
        coin["id"], lookback_days=period_cfg["lookback_days"]
    )
    if not payload:
        return

    live_snapshot = load_live_market_snapshot(extra_ids=(coin["id"],))
    live_coin = (live_snapshot or {}).get("by_id", {}).get(coin["id"], {})
    live_price_usd = live_coin.get("current_price")

    render_selected_coin_header(coin, live_coin)

    try:
        res = compute_volatility_analysis(
            payload["df"],
            period_days=period_cfg["period_days"],
            fx_rate=currency["rate"],
            start_date=period_cfg["start_date"],
            end_date=period_cfg["end_date"],
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    render_source_strip(
        source=payload["source"],
        updated_at=payload["updated_at"],
        date_range=f"{res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
        currency_ctx=currency,
        freshness=compute_freshness_status(payload),
    )

    logo = live_coin.get("image") or coin.get("logo", "")
    live_sub = (
        f"Latest Live Price: {format_money(live_price_usd, symbol=currency['symbol'], rate=currency['rate'])}"
        if live_price_usd
        else "Standard deviation of daily historical returns"
    )

    cards = [
        {
            "title": "Historical Volatility",
            "symbol": coin["symbol"],
            "logo": logo,
            "value": f"{res['volatility_pct']:.2f}%",
            "badge_text": res["level"],
            "badge_tone": res["tone"],
            "subtitle": live_sub,
        },
        {
            "title": "Largest Single-Day Gain",
            "value": f"{res['max_gain_day_pct']:+.2f}%",
            "badge_text": "Best Daily Move",
            "badge_tone": "pos",
            "subtitle": f"Historical daily return ({res['period_days']}D)",
        },
        {
            "title": "Largest Single-Day Drop",
            "value": f"{res['max_drop_day_pct']:+.2f}%",
            "badge_text": "Sharpest Pullback",
            "badge_tone": "neg",
            "subtitle": f"Historical daily return ({res['period_days']}D)",
        },
        {
            "title": "Period Mean Price",
            "value": format_money(res["mean_price_converted"], symbol=currency["symbol"], rate=1.0),
            "badge_text": res["level"].replace(" Volatility", ""),
            "badge_tone": res["tone"],
            "subtitle": f"Average historical price ({currency['code']})",
        },
    ]
    st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="cl-callout">
          <strong>What this means:</strong> {res['explanation']}<br>
          <span class="cl-muted">Historical volatility is calculated from completed daily historical closes.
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
                '<p class="cl-card-desc">Historical day-to-day percentage gain (green) or loss (red).</p>',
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
                '<p class="cl-card-desc">How far historical daily prices swung above or below the period average price.</p>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_fluctuation_chart(res["series_df"]),
                width="stretch",
                config=PLOTLY_CONFIG,
            )
