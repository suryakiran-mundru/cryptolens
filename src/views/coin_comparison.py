"""Section 5: Coin Comparison — Which of the two cryptocurrencies performed better?"""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_coin_comparison, format_money
from src.config import COINS_BY_ID, DEFAULT_PERIOD, PERIOD_OPTIONS, POPULAR_COINS
from src.market_api import compute_freshness_status
from src.ui_charts import (
    PLOTLY_CONFIG,
    build_comparison_chart,
    render_comparison_cards_html,
)
from src.views.helpers import (
    get_active_currency,
    load_coin_history_or_error,
    load_live_market_snapshot,
    render_source_strip,
)


def render_coin_comparison() -> None:
    st.markdown('<h2 class="cl-sec-title">Coin Comparison</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">Which of the two cryptocurrencies performed better during the selected period?</p>',
        unsafe_allow_html=True,
    )

    currency = get_active_currency()
    coin_ids = [c["id"] for c in POPULAR_COINS]
    default_a = st.session_state.get("compare_coin_a", st.session_state.get("selected_coin_id", "bitcoin"))
    if default_a not in COINS_BY_ID:
        default_a = "bitcoin"
    default_b = st.session_state.get("compare_coin_b", "ethereum")
    if default_b not in COINS_BY_ID or default_b == default_a:
        default_b = "solana" if default_a != "solana" else "ethereum"

    default_period = st.session_state.get("selected_period_days", DEFAULT_PERIOD)
    if default_period not in PERIOD_OPTIONS:
        default_period = DEFAULT_PERIOD

    c1, c2, c3 = st.columns([1.2, 1.2, 1.0])
    with c1:
        coin_a_id = st.selectbox(
            "Coin A",
            options=coin_ids,
            index=coin_ids.index(default_a),
            format_func=lambda cid: f"{COINS_BY_ID[cid]['name']} ({COINS_BY_ID[cid]['symbol']})",
            key="cmp_select_a",
        )
    with c2:
        coin_b_id = st.selectbox(
            "Coin B",
            options=coin_ids,
            index=coin_ids.index(default_b),
            format_func=lambda cid: f"{COINS_BY_ID[cid]['name']} ({COINS_BY_ID[cid]['symbol']})",
            key="cmp_select_b",
        )
    with c3:
        period_days = (
            st.segmented_control(
                "Period",
                options=PERIOD_OPTIONS,
                default=default_period,
                format_func=lambda d: f"{d} Days",
                key="cmp_period",
            )
            or default_period
        )

    st.session_state["compare_coin_a"] = coin_a_id
    st.session_state["compare_coin_b"] = coin_b_id
    st.session_state["selected_period_days"] = int(period_days)

    meta_a = COINS_BY_ID[coin_a_id]
    meta_b = COINS_BY_ID[coin_b_id]

    payload_a = load_coin_history_or_error(coin_a_id)
    if not payload_a:
        return
    payload_b = payload_a if coin_b_id == coin_a_id else load_coin_history_or_error(coin_b_id)
    if not payload_b:
        return

    live_snapshot = load_live_market_snapshot()
    by_id = (live_snapshot or {}).get("by_id", {})
    live_a_usd = by_id.get(coin_a_id, {}).get("current_price")
    live_b_usd = by_id.get(coin_b_id, {}).get("current_price")

    try:
        res = compute_coin_comparison(
            payload_a["df"],
            payload_b["df"],
            meta_a["symbol"],
            meta_b["symbol"],
            int(period_days),
            fx_rate=currency["rate"],
            live_price_a_usd=live_a_usd,
            live_price_b_usd=live_b_usd,
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    render_source_strip(
        source=f"{payload_a['source']} + Live Batch Prices",
        updated_at=(live_snapshot or payload_a).get("provider_updated_at") or payload_a["updated_at"],
        date_range=f"Aligned {res['start_date'].strftime('%b %d, %Y')} – {res['end_date'].strftime('%b %d, %Y')}",
        currency_ctx=currency,
        freshness=compute_freshness_status(live_snapshot or payload_a),
    )

    sym = currency["symbol"]
    st.markdown(
        render_comparison_cards_html(
            coin_a={
                "label": f"Coin A: {meta_a['name']} ({meta_a['symbol']})",
                "start_price": format_money(res["starting_price_a"], symbol=sym, rate=1.0),
                "current_price": format_money(res["current_price_a"], symbol=sym, rate=1.0),
                "pct_change": res["pct_change_a"],
            },
            coin_b={
                "label": f"Coin B: {meta_b['name']} ({meta_b['symbol']})",
                "start_price": format_money(res["starting_price_b"], symbol=sym, rate=1.0),
                "current_price": format_money(res["current_price_b"], symbol=sym, rate=1.0),
                "pct_change": res["pct_change_b"],
            },
            period_days=int(period_days),
        ),
        unsafe_allow_html=True,
    )

    spread = abs(res["spread_pp"])
    if coin_a_id == coin_b_id or spread < 0.01:
        summary_msg = (
            f"<strong>Equal Performance:</strong> {meta_a['symbol']} and {meta_b['symbol']} moved "
            f"{res['pct_change_a']:+.2f}% over this {period_days}-day period."
        )
    else:
        winner = meta_a if res["spread_pp"] >= 0 else meta_b
        loser = meta_b if res["spread_pp"] >= 0 else meta_a
        summary_msg = (
            f"<strong>{winner['name']} ({winner['symbol']})</strong> outperformed "
            f"<strong>{loser['name']} ({loser['symbol']})</strong> by "
            f"<strong>+{spread:.2f} percentage points</strong> from {res['start_date'].strftime('%b %d')} "
            f"to {res['end_date'].strftime('%b %d')}."
        )

    st.markdown(
        f"""
        <div class="cl-callout">
          {summary_msg}<br>
          <span class="cl-muted">Why normalize? Even when coins trade at very different prices,
          starting both at <strong>0.00%</strong> on {res['start_date'].strftime('%b %d, %Y')} makes their percentage gains easy to compare ({currency['code']}).</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown(
            f'<p class="cl-card-title">{meta_a["symbol"]} vs. {meta_b["symbol"]} — Normalized Performance (% Change)</p>'
            '<p class="cl-card-desc">Both lines begin at 0.00% on the exact same start date.</p>',
            unsafe_allow_html=True,
        )
        fig = build_comparison_chart(
            res["merged_df"],
            label_a=f"{meta_a['name']} ({meta_a['symbol']})",
            label_b=f"{meta_b['name']} ({meta_b['symbol']})",
            currency_symbol=sym,
        )
        st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
