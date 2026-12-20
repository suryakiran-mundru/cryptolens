"""Section 2: Price Analysis — How has the cryptocurrency price changed?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_price_analysis, format_money
from src.market_api import compute_freshness_status
from src.ui_charts import PLOTLY_CONFIG, build_price_chart, render_kpi_grid_html
from src.views.helpers import (
    get_active_currency,
    get_cached_wishlist,
    load_coin_history_or_error,
    load_live_market_snapshot,
    render_coin_and_period_controls,
    render_selected_coin_header,
    render_source_strip,
    toggle_wishlist_item,
)


def render_price_analysis() -> None:
    st.markdown('<h2 class="cl-sec-title">Price Analysis</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">How has the cryptocurrency price changed?</p>',
        unsafe_allow_html=True,
    )

    coin, period_cfg = render_coin_and_period_controls("price")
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
        res = compute_price_analysis(
            payload["df"],
            period_days=period_cfg["period_days"],
            fx_rate=currency["rate"],
            live_price_usd=live_price_usd,
            start_date=period_cfg["start_date"],
            end_date=period_cfg["end_date"],
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    freshness = compute_freshness_status(live_snapshot or payload)
    render_source_strip(
        source=f"{payload['source']} + Live Batch Price",
        updated_at=(live_snapshot or payload).get("provider_updated_at") or payload["updated_at"],
        date_range=f"{res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
        currency_ctx=currency,
        freshness=freshness,
    )

    wishlist_ids = {i["coin_id"] for i in get_cached_wishlist()}
    is_watched = coin["id"] in wishlist_ids
    if st.button(
        f"{'★ Saved in Wishlist' if is_watched else '☆ Add to Wishlist'} ({coin['symbol']})",
        key=f"price_wl_{coin['id']}",
    ):
        added = toggle_wishlist_item(coin["id"], coin["symbol"], coin["name"])
        st.toast(f"{'Added' if added else 'Removed'} {coin['symbol']} {'to' if added else 'from'} Wishlist.")
        st.rerun()

    sym = currency["symbol"]
    logo = live_coin.get("image") or coin.get("logo", "")
    pct = res["percentage_change"]
    delta_val = res["price_change"]
    is_up = pct >= 0
    arrow = "▲" if is_up else "▼"
    sign = "+" if delta_val >= 0 else "-"
    span_days = res["period_days"]

    cards = [
        {
            "title": "Latest Market Price" if res["uses_live_price"] else "Ending Period Price",
            "symbol": coin["symbol"],
            "logo": logo,
            "value": format_money(res["current_price"], symbol=sym, rate=1.0),
            "badge_text": "API Periodic Live" if res["uses_live_price"] else f"As of {res['end_date'].strftime('%b %d, %Y')}",
            "badge_tone": "neutral",
            "subtitle": f"{coin['name']} ({coin['symbol']}) in {currency['code']}",
        },
        {
            "title": f"{span_days}-Day Percentage Change",
            "value": f"{pct:+.2f}%",
            "badge_text": f"{arrow} {sign}{format_money(abs(delta_val), symbol=sym, rate=1.0)}",
            "badge_tone": "pos" if is_up else "neg",
            "subtitle": f"From {format_money(res['starting_price'], symbol=sym, rate=1.0)} on {res['start_date'].strftime('%b %d')}",
        },
        {
            "title": f"{span_days}-Day High",
            "value": format_money(res["highest_price"], symbol=sym, rate=1.0),
            "badge_text": "Period Peak",
            "badge_tone": "pos",
            "subtitle": f"Highest price ({period_cfg['label']})",
        },
        {
            "title": f"{span_days}-Day Low",
            "value": format_money(res["lowest_price"], symbol=sym, rate=1.0),
            "badge_text": "Period Floor",
            "badge_tone": "neg",
            "subtitle": f"Lowest price ({period_cfg['label']})",
        },
    ]
    st.markdown(render_kpi_grid_html(cards), unsafe_allow_html=True)
    st.write("")

    with st.container(border=True):
        st.markdown(
            f'<p class="cl-card-title">{coin["name"]} ({coin["symbol"]}) — {period_cfg["label"]} Price History ({currency["code"]})</p>'
            f'<p class="cl-card-desc">Starting Price: {format_money(res["starting_price"], symbol=sym, rate=1.0)} → Ending Price: {format_money(res["current_price"], symbol=sym, rate=1.0)} ({pct:+.2f}%)</p>',
            unsafe_allow_html=True,
        )
        fig = build_price_chart(
            res["series_df"],
            coin["name"],
            is_up,
            currency_symbol=sym,
        )
        st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
