"""Section 4: Trading Volume Analysis — How active is cryptocurrency trading?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_volume_analysis, format_compact_money
from src.market_api import compute_freshness_status
from src.ui_charts import PLOTLY_CONFIG, build_volume_chart, render_kpi_grid_html
from src.views.helpers import (
    get_active_currency,
    load_coin_history_or_error,
    load_live_market_snapshot,
    render_coin_and_period_controls,
    render_selected_coin_header,
    render_source_strip,
)


def render_volume_analysis() -> None:
    st.markdown('<h2 class="cl-sec-title">Volume Analysis</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">How active is cryptocurrency trading?</p>',
        unsafe_allow_html=True,
    )

    coin, period_cfg = render_coin_and_period_controls("volume")
    currency = get_active_currency()

    payload = load_coin_history_or_error(
        coin["id"], lookback_days=period_cfg["lookback_days"]
    )
    if not payload:
        return

    live_snapshot = load_live_market_snapshot(extra_ids=(coin["id"],))
    live_coin = (live_snapshot or {}).get("by_id", {}).get(coin["id"], {})
    live_vol_usd = live_coin.get("total_volume")

    render_selected_coin_header(coin, live_coin)

    try:
        res = compute_volume_analysis(
            payload["df"],
            period_days=period_cfg["period_days"],
            fx_rate=currency["rate"],
            live_volume_usd=live_vol_usd,
            start_date=period_cfg["start_date"],
            end_date=period_cfg["end_date"],
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    render_source_strip(
        source=f"{payload['source']} + Live 24h Volume",
        updated_at=(live_snapshot or payload).get("provider_updated_at") or payload["updated_at"],
        date_range=f"{res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
        currency_ctx=currency,
        freshness=compute_freshness_status(live_snapshot or payload),
    )

    sym = currency["symbol"]
    logo = live_coin.get("image") or coin.get("logo", "")
    vs_prev = res["vs_prev_7d_pct"]
    vs_avg = res["vs_period_avg_pct"]
    ratio = res["volume_ratio"]
    span_days = res["period_days"]

    cards = [
        {
            "title": "Latest 24h Volume" if res["uses_live_volume"] else "Ending Daily Volume",
            "symbol": coin["symbol"],
            "logo": logo,
            "value": format_compact_money(res["current_volume"], symbol=sym, rate=1.0),
            "badge_text": f"{'▲' if vs_avg >= 0 else '▼'} {vs_avg:+.1f}% vs Avg",
            "badge_tone": "pos" if vs_avg >= 0 else "neg",
            "subtitle": f"API Periodic Live ({currency['code']})" if res["uses_live_volume"] else f"As of {res['end_date'].strftime('%b %d, %Y')}",
        },
        {
            "title": f"{span_days}-Day Average Volume",
            "value": format_compact_money(res["average_volume"], symbol=sym, rate=1.0),
            "badge_text": "Historical Baseline",
            "badge_tone": "neutral",
            "subtitle": f"Mean daily volume ({span_days}D)",
        },
        {
            "title": "Previous 7-Day Average",
            "value": format_compact_money(res["previous_7d_avg"], symbol=sym, rate=1.0),
            "badge_text": f"{'▲' if vs_prev >= 0 else '▼'} {vs_prev:+.1f}% Change",
            "badge_tone": "pos" if vs_prev >= 0 else "neg",
            "subtitle": "Latest volume vs prior 7 days",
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
          Compared with the historical previous 7-day average ({format_compact_money(res['previous_7d_avg'], symbol=sym, rate=1.0)}),
          volume changed by <strong>{vs_prev:+.1f}%</strong>.</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown(
            f'<p class="cl-card-title">{coin["name"]} ({coin["symbol"]}) — {period_cfg["label"]} Trading Volume ({currency["code"]})</p>'
            '<p class="cl-card-desc">Blue bars highlight days when trading volume exceeded the period average.</p>',
            unsafe_allow_html=True,
        )
        fig = build_volume_chart(
            res["series_df"],
            average_volume=res["average_volume"],
            previous_7d_avg=res["previous_7d_avg"],
            currency_symbol=sym,
        )
        st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
