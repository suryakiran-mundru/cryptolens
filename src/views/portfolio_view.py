"""Portfolio Management, Watchlist, Price Alerts, and CSV/PDF Investment Reports."""

from __future__ import annotations

from datetime import date
import streamlit as st

from src.database import MarketRepository
from src.market_api import fetch_coin_chart_and_ohlc, fetch_market_coins
from src.portfolio import (
    add_holding,
    create_portfolio,
    create_price_alert,
    delete_alert,
    delete_holding,
    delete_portfolio,
    evaluate_holdings,
    evaluate_user_alerts,
    generate_portfolio_csv,
    generate_portfolio_pdf,
    list_alerts,
    list_holdings,
    list_user_portfolios,
    list_watchlist,
    toggle_watchlist,
)
from src.ui_charts import render_kpi_grid_html
from src.views.helpers import (
    PLOTLY_MOBILE_CONFIG,
    build_portfolio_allocation_figure,
    build_portfolio_performance_figure,
    format_price_usd,
    navigate_to,
    pct_span,
    require_registered_banner,
)


def render_portfolio_view(repo: MarketRepository) -> None:
    st.markdown("### 💼 Portfolio, Watchlist & Alerts")
    if not require_registered_banner("portfolios, watchlists, and price alerts"):
        return

    user = st.session_state["user"]
    user_id = user["user_id"]

    market_coins, market_source, updated_at = fetch_market_coins(page=1, per_page=100)
    coins_by_id = {c["id"]: c for c in market_coins}

    # Check live price alerts
    newly_triggered = evaluate_user_alerts(repo, user_id, coins_by_id)
    for t in newly_triggered:
        st.warning(
            f"🔔 **Alert Triggered:** {t['coin_name']} ({t['coin_symbol']}) crossed "
            f"{t['condition']} ${t['target_price_usd']:,.2f} (live: {format_price_usd(t['triggered_price_usd'])})."
        )

    tab_port, tab_watch, tab_alerts = st.tabs(["💼 Portfolios & Reports", "★ Watchlist", "🔔 Price Alerts"])

    # --- TAB 1: PORTFOLIOS & REPORTS ---
    with tab_port:
        portfolios = list_user_portfolios(repo, user_id)
        if not portfolios:
            pid = create_portfolio(repo, user_id, "Main Portfolio", "Primary crypto holdings")
            portfolios = list_user_portfolios(repo, user_id)

        p_map = {p["portfolio_id"]: p["name"] for p in portfolios}

        top_l, top_r = st.columns([2, 1.3])
        with top_l:
            selected_pid = st.selectbox(
                "Active Portfolio",
                options=list(p_map.keys()),
                format_func=lambda k: p_map[k],
                key="port_active_select",
            )
        with top_r:
            with st.expander("Create / Delete Portfolio"):
                new_pname = st.text_input("New Portfolio Name", placeholder="e.g., Long-Term Hodl", key="new_p_name")
                new_pdesc = st.text_input("Description (optional)", key="new_p_desc")
                if st.button("Create Portfolio", width="stretch", key="btn_create_port"):
                    try:
                        create_portfolio(repo, user_id, new_pname, new_pdesc)
                        st.success(f"Created portfolio '{new_pname}'.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                if len(portfolios) > 1:
                    if st.button(f"Delete '{p_map[selected_pid]}'", width="stretch", key="btn_del_port"):
                        delete_portfolio(repo, user_id, selected_pid)
                        st.rerun()

        holdings = list_holdings(repo, user_id, portfolio_id=selected_pid)
        eval_df, p_sum = evaluate_holdings(holdings, coins_by_id)

        tot_pnl = p_sum["total_pnl_usd"]
        day_pnl = p_sum["daily_pnl_usd"]
        ret_pct = p_sum["overall_return_pct"]

        kpi_cards = [
            {
                "title": "Total Investment",
                "value": format_price_usd(p_sum["total_invested_usd"]),
                "badge_text": f"{p_sum['unique_coins']} Cryptocurrencies",
                "badge_tone": "neutral",
                "subtitle": f"Portfolio: {p_map[selected_pid]}",
            },
            {
                "title": "Current Portfolio Value",
                "value": format_price_usd(p_sum["current_value_usd"]),
                "badge_text": f"Return: {ret_pct:+.2f}%",
                "badge_tone": "pos" if ret_pct >= 0 else "neg",
                "subtitle": f"Updated: {updated_at}",
            },
            {
                "title": "Total Profit & Loss",
                "value": f"{'+' if tot_pnl >= 0 else '-'}{format_price_usd(abs(tot_pnl))}",
                "badge_text": f"{'▲' if tot_pnl >= 0 else '▼'} {ret_pct:+.2f}%",
                "badge_tone": "pos" if tot_pnl >= 0 else "neg",
                "subtitle": "Overall return on cost basis",
            },
            {
                "title": "Daily Profit & Loss",
                "value": f"{'+' if day_pnl >= 0 else '-'}{format_price_usd(abs(day_pnl))}",
                "badge_text": "24h Market Move",
                "badge_tone": "pos" if day_pnl >= 0 else "neg",
                "subtitle": market_source,
            },
        ]
        st.markdown(render_kpi_grid_html(kpi_cards), unsafe_allow_html=True)
        st.write("")

        # Add Holding Form
        with st.expander("➕ Add Cryptocurrency Investment"):
            coin_choices = {c["id"]: f"{c['name']} ({str(c['symbol']).upper()})" for c in market_coins}
            ac1, ac2, ac3 = st.columns(3)
            with ac1:
                add_cid = st.selectbox(
                    "Cryptocurrency",
                    options=list(coin_choices.keys()),
                    format_func=lambda k: coin_choices[k],
                    key="port_add_coin",
                )
            with ac2:
                add_qty = st.number_input("Quantity", min_value=0.0001, value=1.0, format="%.4f", key="port_add_qty")
            with ac3:
                live_p = float(coins_by_id[add_cid].get("current_price") or 1.0)
                add_buy = st.number_input("Buy Price (USD)", min_value=0.000001, value=live_p, format="%.4f", key="port_add_buy")

            ac4, ac5 = st.columns(2)
            with ac4:
                add_date = st.date_input("Purchase Date", value=date.today(), key="port_add_date")
            with ac5:
                add_notes = st.text_input("Notes (optional)", placeholder="e.g., Coinbase DCA", key="port_add_notes")

            if st.button("Add Investment to Portfolio", type="primary", width="stretch", key="btn_add_holding"):
                meta = coins_by_id[add_cid]
                try:
                    add_holding(
                        repo,
                        user_id,
                        selected_pid,
                        add_cid,
                        str(meta["symbol"]).upper(),
                        meta["name"],
                        add_qty,
                        add_buy,
                        add_date.isoformat(),
                        add_notes,
                    )
                    st.success(f"Added {add_qty} {str(meta['symbol']).upper()}!")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        if eval_df.empty:
            st.info("This portfolio has no investments yet. Use **➕ Add Cryptocurrency Investment** above to start tracking.")
        else:
            # Charts
            ch1, ch2 = st.columns(2)
            with ch1:
                with st.container(border=True):
                    st.markdown('<p class="cl-card-title">Portfolio Performance (30D)</p>', unsafe_allow_html=True)
                    fig_perf = build_portfolio_performance_figure(eval_df, fetch_coin_chart_and_ohlc)
                    if fig_perf.data:
                        st.plotly_chart(fig_perf, width="stretch", config=PLOTLY_MOBILE_CONFIG)
            with ch2:
                with st.container(border=True):
                    st.markdown('<p class="cl-card-title">Asset Allocation</p>', unsafe_allow_html=True)
                    st.plotly_chart(
                        build_portfolio_allocation_figure(eval_df),
                        width="stretch",
                        config=PLOTLY_MOBILE_CONFIG,
                    )

            # Holdings List + Delete
            with st.container(border=True):
                st.markdown('<p class="cl-card-title">Holdings & Profit/Loss</p>', unsafe_allow_html=True)
                for _, row in eval_df.iterrows():
                    r1, r2, r3, r4 = st.columns([1.8, 1.5, 1.5, 0.8])
                    r1.markdown(
                        f"**{row['coin_name']} ({row['coin_symbol']})**  \n"
                        f"<span style='font-size:0.8rem;opacity:0.75;'>Qty: {row['quantity']:.4g} · Buy: {format_price_usd(row['buy_price_usd'])}</span>",
                        unsafe_allow_html=True,
                    )
                    r2.markdown(
                        f"**{format_price_usd(row['current_value_usd'])}**  \n"
                        f"<span style='font-size:0.8rem;opacity:0.75;'>Live: {format_price_usd(row['current_price_usd'])}</span>",
                        unsafe_allow_html=True,
                    )
                    r3.markdown(
                        f"{pct_span(row['pnl_pct'])}  \n"
                        f"<span style='font-size:0.8rem;'>P&L: {'+' if row['pnl_usd'] >= 0 else '-'}{format_price_usd(abs(row['pnl_usd']))}</span>",
                        unsafe_allow_html=True,
                    )
                    if r4.button("🗑️", key=f"del_h_{row['holding_id']}", help="Remove holding", width="stretch"):
                        delete_holding(repo, user_id, row["holding_id"])
                        st.rerun()

            # Export Reports (CSV + PDF)
            with st.container(border=True):
                st.markdown('<p class="cl-card-title">📄 Export Investment Reports</p>', unsafe_allow_html=True)
                e1, e2 = st.columns(2)
                csv_bytes = generate_portfolio_csv(eval_df)
                pdf_bytes = generate_portfolio_pdf(
                    user_name=user["full_name"],
                    portfolio_name=p_map[selected_pid],
                    summary=p_sum,
                    eval_df=eval_df,
                )
                e1.download_button(
                    "⬇️ Download CSV Report",
                    data=csv_bytes,
                    file_name=f"cryptolens_{p_map[selected_pid].lower().replace(' ', '_')}.csv",
                    mime="text/csv",
                    width="stretch",
                )
                e2.download_button(
                    "⬇️ Download PDF Report",
                    data=pdf_bytes,
                    file_name=f"cryptolens_{p_map[selected_pid].lower().replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    width="stretch",
                )

    # --- TAB 2: WATCHLIST ---
    with tab_watch:
        watched = list_watchlist(repo, user_id)
        if not watched:
            st.info("Your Watchlist is empty. Click ☆ on any coin in Market Explorer or Coin Details to follow it.")
        else:
            for w in watched:
                live = coins_by_id.get(w["coin_id"], {})
                chg = live.get("price_change_percentage_24h_in_currency")
                with st.container(border=True):
                    wc1, wc2, wc3, wc4 = st.columns([2, 1.5, 1, 1])
                    wc1.markdown(f"**{w['coin_name']}** ({w['coin_symbol']})")
                    wc2.markdown(
                        f"**{format_price_usd(live.get('current_price'))}** · {pct_span(chg)}",
                        unsafe_allow_html=True,
                    )
                    if wc3.button("Details", key=f"wl_det_{w['coin_id']}", width="stretch"):
                        navigate_to("Details", coin_id=w["coin_id"])
                    if wc4.button("Remove", key=f"wl_rm_{w['coin_id']}", width="stretch"):
                        toggle_watchlist(repo, user_id, w["coin_id"], w["coin_symbol"], w["coin_name"])
                        st.rerun()

    # --- TAB 3: PRICE ALERTS ---
    with tab_alerts:
        with st.expander("➕ Create New Price Alert", expanded=True):
            coin_choices = {c["id"]: f"{c['name']} ({str(c['symbol']).upper()})" for c in market_coins}
            al1, al2, al3 = st.columns(3)
            with al1:
                al_cid = st.selectbox("Coin", list(coin_choices.keys()), format_func=lambda k: coin_choices[k], key="al_cid")
            with al2:
                al_cond = st.selectbox("Condition", ["above", "below"], key="al_cond")
            with al3:
                cur_p = float(coins_by_id[al_cid].get("current_price") or 1.0)
                al_target = st.number_input("Target Price (USD)", min_value=0.000001, value=cur_p * 1.05, format="%.4f", key="al_target")
            if st.button("Save Price Alert", type="primary", width="stretch", key="btn_save_alert"):
                meta = coins_by_id[al_cid]
                create_price_alert(repo, user_id, al_cid, str(meta["symbol"]).upper(), meta["name"], al_cond, al_target)
                st.success("Price alert saved!")
                st.rerun()

        alerts = list_alerts(repo, user_id)
        if not alerts:
            st.caption("No price alerts created yet.")
        else:
            for a in alerts:
                status = "🟢 Active" if int(a["is_active"] or 0) == 1 else f"🔔 Triggered ({a['triggered_at']})"
                with st.container(border=True):
                    ac1, ac2, ac3 = st.columns([2.4, 1.5, 0.8])
                    ac1.markdown(
                        f"**{a['coin_name']} ({a['coin_symbol']})** — notify when **{a['condition']} {format_price_usd(a['target_price_usd'])}**"
                    )
                    ac2.write(status)
                    if ac3.button("Delete", key=f"del_al_{a['alert_id']}", width="stretch"):
                        delete_alert(repo, user_id, a["alert_id"])
                        st.rerun()
