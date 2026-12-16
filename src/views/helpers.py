"""Shared formatting, chart builders, and guard helpers across CryptoLens views."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PLOTLY_MOBILE_CONFIG = {"displayModeBar": False, "responsive": True}


def navigate_to(page: str, coin_id: str | None = None) -> None:
    """Navigate cleanly to a target CryptoLens page."""
    st.session_state["current_page"] = page
    if coin_id:
        st.session_state["selected_coin_id"] = coin_id
    st.rerun()


def format_compact_usd(val: float | None) -> str:
    if val is None:
        return "N/A"
    v = float(val)
    if abs(v) >= 1_000_000_000_000:
        return f"${v / 1_000_000_000_000:,.2f}T"
    if abs(v) >= 1_000_000_000:
        return f"${v / 1_000_000_000:,.2f}B"
    if abs(v) >= 1_000_000:
        return f"${v / 1_000_000:,.2f}M"
    if abs(v) >= 1_000:
        return f"${v:,.0f}"
    if abs(v) < 1 and v != 0:
        return f"${v:,.5f}"
    return f"${v:,.2f}"


def format_price_usd(val: float | None) -> str:
    if val is None:
        return "N/A"
    v = float(val)
    if abs(v) < 0.01 and v != 0:
        return f"${v:,.6f}"
    if abs(v) < 1 and v != 0:
        return f"${v:,.4f}"
    return f"${v:,.2f}"


def format_supply(val: float | None, symbol: str = "") -> str:
    if val is None:
        return "Unlimited / N/A"
    v = float(val)
    suffix = f" {symbol.upper()}" if symbol else ""
    if v >= 1_000_000_000:
        return f"{v / 1_000_000_000:,.2f}B{suffix}"
    if v >= 1_000_000:
        return f"{v / 1_000_000:,.2f}M{suffix}"
    return f"{v:,.0f}{suffix}"


def pct_span(pct: float | None) -> str:
    if pct is None:
        return '<span style="color:#64748b;">—</span>'
    v = float(pct)
    color = "#059669" if v >= 0 else "#e11d48"
    arrow = "▲" if v >= 0 else "▼"
    return f'<span style="color:{color};font-weight:700;">{arrow} {v:+.2f}%</span>'


def is_guest() -> bool:
    return bool(st.session_state.get("is_guest", False) and not st.session_state.get("user"))


def require_registered_banner(feature_name: str) -> bool:
    """Return True if user is authenticated; otherwise show guest notice and return False."""
    if not is_guest():
        return True
    st.info(
        f"You are exploring as a **Guest**. Sign in or create a free account to permanently save **{feature_name}**."
    )
    if st.button("Sign In / Register", key=f"guest_cta_{feature_name}"):
        st.session_state["show_auth_modal"] = True
        st.rerun()
    return False


def build_detail_price_figure(price_df: pd.DataFrame, coin_name: str) -> go.Figure:
    fig = go.Figure()
    is_up = (
        float(price_df["price_usd"].iloc[-1]) >= float(price_df["price_usd"].iloc[0])
        if len(price_df) >= 2
        else True
    )
    color = "#059669" if is_up else "#e11d48"
    fill_color = "rgba(5, 150, 105, 0.09)" if is_up else "rgba(225, 29, 72, 0.09)"

    fig.add_trace(
        go.Scatter(
            x=price_df["timestamp"],
            y=price_df["price_usd"],
            mode="lines",
            name=f"{coin_name} (USD)",
            line=dict(color=color, width=2.5),
            fill="tozeroy",
            fillcolor=fill_color,
            hovertemplate="<b>%{x|%b %d, %Y %H:%M}</b><br>Price: $%{y:,.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        margin=dict(l=4, r=4, t=24, b=4),
        height=310,
        hovermode="x unified",
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(
            title="Price (USD)",
            tickprefix="$",
            gridcolor="rgba(148,163,184,0.20)",
            fixedrange=True,
        ),
        xaxis=dict(title="", showgrid=False, fixedrange=True),
        showlegend=False,
    )
    return fig


def build_candlestick_figure(ohlc_df: pd.DataFrame, coin_name: str) -> go.Figure:
    fig = go.Figure(
        data=[
            go.Candlestick(
                x=ohlc_df["timestamp"],
                open=ohlc_df["open"],
                high=ohlc_df["high"],
                low=ohlc_df["low"],
                close=ohlc_df["close"],
                name=coin_name,
                increasing_line_color="#059669",
                decreasing_line_color="#e11d48",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=4, r=4, t=24, b=4),
        height=310,
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_rangeslider_visible=False,
        yaxis=dict(
            title="Price (USD)",
            tickprefix="$",
            gridcolor="rgba(148,163,184,0.20)",
            fixedrange=True,
        ),
        xaxis=dict(title="", showgrid=False, fixedrange=True),
    )
    return fig


def build_market_overview_figure(coins: list[dict[str, Any]]) -> go.Figure:
    top = coins[:10]
    names = [str(c.get("symbol", "")).upper() for c in top]
    changes = [
        float(c.get("price_change_percentage_24h_in_currency") or c.get("price_change_percentage_24h") or 0.0)
        for c in top
    ]
    colors = ["#059669" if ch >= 0 else "#e11d48" for ch in changes]
    fig = go.Figure(
        go.Bar(
            x=names,
            y=changes,
            marker_color=colors,
            hovertemplate="<b>%{x}</b><br>24h Change: %{y:+.2f}%<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color="#64748b")
    fig.update_layout(
        margin=dict(l=4, r=4, t=20, b=4),
        height=270,
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(title="24h %", ticksuffix="%", gridcolor="rgba(148,163,184,0.20)", fixedrange=True),
        xaxis=dict(title="", showgrid=False, fixedrange=True),
        showlegend=False,
    )
    return fig


def build_portfolio_allocation_figure(eval_df: pd.DataFrame) -> go.Figure:
    grouped = eval_df.groupby("coin_symbol", as_index=False)["current_value_usd"].sum()
    fig = go.Figure(
        go.Pie(
            labels=grouped["coin_symbol"],
            values=grouped["current_value_usd"],
            hole=0.48,
            textinfo="label+percent",
            hovertemplate="<b>%{label}</b><br>Value: $%{value:,.2f} (%{percent})<extra></extra>",
        )
    )
    fig.update_layout(
        margin=dict(l=4, r=4, t=20, b=4),
        height=290,
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.12, xanchor="center", x=0.5),
    )
    return fig


def build_portfolio_performance_figure(
    eval_df: pd.DataFrame, fetch_chart_fn
) -> go.Figure:
    """Estimate 30-day portfolio valuation trajectory from held coins' historical prices."""
    if eval_df.empty:
        return go.Figure()

    qty_by_coin = eval_df.groupby("coin_id")["quantity"].sum().to_dict()
    total_invested = float(eval_df["invested_usd"].sum())

    series_frames = []
    for cid, qty in list(qty_by_coin.items())[:8]:  # Cap API fanout cleanly
        price_df, _, _ = fetch_chart_fn(cid, "30D")
        if price_df.empty:
            continue
        sub = price_df.copy()
        sub["day"] = pd.to_datetime(sub["timestamp"]).dt.date
        sub = sub.groupby("day", as_index=False)["price_usd"].last()
        sub[f"val_{cid}"] = sub["price_usd"] * float(qty)
        series_frames.append(sub[["day", f"val_{cid}"]])

    if not series_frames:
        return go.Figure()

    merged = series_frames[0]
    for frame in series_frames[1:]:
        merged = pd.merge(merged, frame, on="day", how="outer")
    merged = merged.sort_values("day").ffill().bfill()
    val_cols = [c for c in merged.columns if c.startswith("val_")]
    merged["total_value"] = merged[val_cols].sum(axis=1)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=merged["day"],
            y=merged["total_value"],
            mode="lines+markers",
            name="Portfolio Value (USD)",
            line=dict(color="#4f46e5", width=2.6),
            marker=dict(size=4),
            fill="tozeroy",
            fillcolor="rgba(79, 70, 229, 0.08)",
            hovertemplate="<b>%{x}</b><br>Value: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_hline(
        y=total_invested,
        line_dash="dash",
        line_color="#64748b",
        annotation_text=f"Cost Basis: ${total_invested:,.2f}",
        annotation_position="top left",
    )
    fig.update_layout(
        margin=dict(l=4, r=4, t=28, b=4),
        height=270,
        dragmode=False,
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(title="Value (USD)", tickprefix="$", gridcolor="rgba(148,163,184,0.20)", fixedrange=True),
        xaxis=dict(title="", showgrid=False, fixedrange=True),
        showlegend=False,
    )
    return fig


def sparkline_svg_or_text(prices: list[float] | None) -> str:
    """Compact inline SVG sparkline for 7-day trend."""
    if not prices or len(prices) < 2:
        return "—"
    pts = [float(p) for p in prices if p is not None]
    if len(pts) < 2:
        return "—"
    # Downsample to <=24 points for lightweight rendering
    if len(pts) > 24:
        step = max(1, len(pts) // 24)
        pts = pts[::step] + [pts[-1]]
    mn, mx = min(pts), max(pts)
    span = mx - mn or 1.0
    w, h = 92, 26
    coords = []
    for i, p in enumerate(pts):
        x = (i / (len(pts) - 1)) * w
        y = h - 3 - ((p - mn) / span) * (h - 6)
        coords.append(f"{x:.1f},{y:.1f}")
    stroke = "#059669" if pts[-1] >= pts[0] else "#e11d48"
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
        f'<polyline fill="none" stroke="{stroke}" stroke-width="1.8" points="{" ".join(coords)}" />'
        "</svg>"
    )
