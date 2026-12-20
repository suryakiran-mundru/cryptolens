"""Section 5: Coin Comparison — Compare two coins with 7D, 30D, or Custom Time Period & Logos."""

from __future__ import annotations

import streamlit as st

from src.analytics import compute_coin_comparison, format_money
from src.market_api import compute_freshness_status
from src.ui_charts import (
    PLOTLY_CONFIG,
    build_comparison_chart,
    render_coin_logo_html,
    render_comparison_cards_html,
)
from src.views.helpers import (
    get_active_currency,
    get_available_coins_map,
    load_coin_history_or_error,
    load_live_market_snapshot,
    render_period_selector_with_custom,
    render_source_strip,
)


def render_coin_comparison() -> None:
    st.markdown('<h2 class="cl-sec-title">Coin Comparison</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="cl-sec-question">Which of the two cryptocurrencies performed better during the selected period?</p>',
        unsafe_allow_html=True,
    )

    currency = get_active_currency()
    coins_map = get_available_coins_map()
    coin_ids = list(coins_map.keys())

    default_a = st.session_state.get("compare_coin_a", st.session_state.get("selected_coin_id", "bitcoin"))
    if default_a not in coins_map:
        default_a = "bitcoin"
    default_b = st.session_state.get("compare_coin_b", "ethereum")
    if default_b not in coins_map or default_b == default_a:
        default_b = "solana" if default_a != "solana" else "ethereum"

    c1, c2, c3 = st.columns([1.15, 1.15, 1.35])
    with c1:
        coin_a_id = st.selectbox(
            "Coin A",
            options=coin_ids,
            index=coin_ids.index(default_a),
            format_func=lambda cid: f"{coins_map[cid]['name']} ({coins_map[cid]['symbol']})",
            key="cmp_select_a",
        )
    with c2:
        coin_b_id = st.selectbox(
            "Coin B",
            options=coin_ids,
            index=coin_ids.index(default_b),
            format_func=lambda cid: f"{coins_map[cid]['name']} ({coins_map[cid]['symbol']})",
            key="cmp_select_b",
        )
    with c3:
        period_cfg = render_period_selector_with_custom("cmp")

    st.session_state["compare_coin_a"] = coin_a_id
    st.session_state["compare_coin_b"] = coin_b_id

    meta_a = coins_map[coin_a_id]
    meta_b = coins_map[coin_b_id]

    lookback = period_cfg["lookback_days"]
    payload_a = load_coin_history_or_error(coin_a_id, lookback_days=lookback)
    if not payload_a:
        return
    payload_b = payload_a if coin_b_id == coin_a_id else load_coin_history_or_error(coin_b_id, lookback_days=lookback)
    if not payload_b:
        return

    live_snapshot = load_live_market_snapshot(extra_ids=(coin_a_id, coin_b_id))
    by_id = (live_snapshot or {}).get("by_id", {})
    live_a = by_id.get(coin_a_id, {})
    live_b = by_id.get(coin_b_id, {})

    logo_a = live_a.get("image") or meta_a.get("logo", "")
    logo_b = live_b.get("image") or meta_b.get("logo", "")

    # Show selected coins with official logos
    st.markdown(
        f'<div style="display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin:0.15rem 0 0.65rem 0;">'
        f'<span style="display:inline-flex;align-items:center;gap:7px;font-weight:700;color:#F8FAFC;">'
        f'{render_coin_logo_html(logo_a, meta_a["symbol"], meta_a["name"], 26)}'
        f'{meta_a["name"]} ({meta_a["symbol"]})</span>'
        f'<span style="color:#38BDF8;font-weight:700;font-size:0.85rem;">VS</span>'
        f'<span style="display:inline-flex;align-items:center;gap:7px;font-weight:700;color:#F8FAFC;">'
        f'{render_coin_logo_html(logo_b, meta_b["symbol"], meta_b["name"], 26)}'
        f'{meta_b["name"]} ({meta_b["symbol"]})</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    try:
        res = compute_coin_comparison(
            payload_a["df"],
            payload_b["df"],
            meta_a["symbol"],
            meta_b["symbol"],
            period_days=period_cfg["period_days"],
            fx_rate=currency["rate"],
            live_price_a_usd=live_a.get("current_price"),
            live_price_b_usd=live_b.get("current_price"),
            start_date=period_cfg["start_date"],
            end_date=period_cfg["end_date"],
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
                "label": f"{meta_a['name']} ({meta_a['symbol']})",
                "symbol": meta_a["symbol"],
                "logo": logo_a,
                "start_price": format_money(res["starting_price_a"], symbol=sym, rate=1.0),
                "current_price": format_money(res["current_price_a"], symbol=sym, rate=1.0),
                "pct_change": res["pct_change_a"],
            },
            coin_b={
                "label": f"{meta_b['name']} ({meta_b['symbol']})",
                "symbol": meta_b["symbol"],
                "logo": logo_b,
                "start_price": format_money(res["starting_price_b"], symbol=sym, rate=1.0),
                "current_price": format_money(res["current_price_b"], symbol=sym, rate=1.0),
                "pct_change": res["pct_change_b"],
            },
            period_label=period_cfg["label"],
        ),
        unsafe_allow_html=True,
    )

    spread = abs(res["spread_pp"])
    if coin_a_id == coin_b_id or spread < 0.01:
        summary_msg = (
            f"<strong>Equal Performance:</strong> {meta_a['symbol']} and {meta_b['symbol']} moved "
            f"{res['pct_change_a']:+.2f}% from {res['start_date'].strftime('%b %d, %Y')} to {res['end_date'].strftime('%b %d, %Y')}."
        )
    else:
        winner = meta_a if res["spread_pp"] >= 0 else meta_b
        loser = meta_b if res["spread_pp"] >= 0 else meta_a
        summary_msg = (
            f"<strong>{winner['name']} ({winner['symbol']})</strong> outperformed "
            f"<strong>{loser['name']} ({loser['symbol']})</strong> by "
            f"<strong>+{spread:.2f} percentage points</strong> between {res['start_date'].strftime('%b %d, %Y')} "
            f"and {res['end_date'].strftime('%b %d, %Y')}."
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
            f'<p class="cl-card-title">{meta_a["symbol"]} vs. {meta_b["symbol"]} — Normalized Performance ({period_cfg["label"]})</p>'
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
