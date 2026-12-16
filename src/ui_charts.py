"""High-clarity, mobile-friendly Plotly figures and HTML card helpers for CryptoLens."""

from __future__ import annotations

import html
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go

from src.analytics import format_units


def format_sync_timestamp(raw_iso: str) -> str:
    """Format UTC ISO timestamp into a clean human-readable string."""
    try:
        dt = datetime.fromisoformat(str(raw_iso))
        return dt.strftime("%b %d, %Y · %H:%M UTC")
    except ValueError:
        return str(raw_iso)


def render_kpi_card_html(
    title: str,
    value: str,
    badge_text: str,
    badge_tone: str,
    subtitle: str,
) -> str:
    """Render a clean, unambiguous KPI card for the responsive 4-col / 2x2 mobile grid."""
    tone_class = {
        "pos": "cl-badge-pos",
        "neg": "cl-badge-neg",
        "neutral": "cl-badge-neutral",
    }.get(badge_tone, "cl-badge-neutral")

    return (
        '<div class="cl-kpi-card">'
        f'<div class="cl-kpi-title">{html.escape(title)}</div>'
        f'<div class="cl-kpi-value">{html.escape(value)}</div>'
        f'<div class="cl-kpi-badge {tone_class}">{html.escape(badge_text)}</div>'
        f'<div class="cl-kpi-sub">{html.escape(subtitle)}</div>'
        "</div>"
    )


def render_kpi_grid_html(cards: list[dict[str, str]]) -> str:
    """Render a list of KPI card specs inside a single responsive CSS grid."""
    inner = "".join(
        render_kpi_card_html(
            title=c["title"],
            value=c["value"],
            badge_text=c["badge_text"],
            badge_tone=c["badge_tone"],
            subtitle=c["subtitle"],
        )
        for c in cards
    )
    return f'<div class="cl-kpi-grid">{inner}</div>'


def render_comparison_cards_html(
    coin_a_data: dict[str, str],
    coin_b_data: dict[str, str],
    period_days: int,
) -> str:
    """Render mobile-friendly side-by-side coin comparison cards (no horizontal scroll)."""

    def _card(data: dict[str, str], accent: str) -> str:
        tone = "cl-badge-pos" if data["is_up"] else "cl-badge-neg"
        return (
            f'<div class="cl-cmp-card" style="border-top: 3px solid {accent};">'
            f'<div class="cl-cmp-head">'
            f'<span class="cl-cmp-name">{html.escape(data["name"])}</span>'
            f'<span class="cl-kpi-badge {tone}">{html.escape(data["change_pct"])}</span>'
            f"</div>"
            '<div class="cl-cmp-rows">'
            f'<div><span>Close (USD)</span><strong>{html.escape(data["close_usd"])}</strong></div>'
            f'<div><span>7-Day MA</span><strong>{html.escape(data["ma_7d_usd"])}</strong></div>'
            f'<div><span>{period_days}D Volatility</span><strong>{html.escape(data["volatility"])}</strong></div>'
            f'<div><span>Latest Volume</span><strong>{html.escape(data["volume_units"])}</strong></div>'
            "</div>"
            "</div>"
        )

    return (
        '<div class="cl-cmp-grid">'
        + _card(coin_a_data, "#4f46e5")
        + _card(coin_b_data, "#0891b2")
        + "</div>"
    )


def build_price_ma_figure(window_df: pd.DataFrame, coin_meta: dict) -> go.Figure:
    """Plot closing price (USD) with subtle area fill and 7-day moving average."""
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=window_df["trade_date"],
            y=window_df["close_usd"],
            mode="lines+markers",
            name="Closing Price (USD)",
            line=dict(color=coin_meta["color"], width=2.8),
            marker=dict(size=5),
            fill="tozeroy",
            fillcolor="rgba(79, 70, 229, 0.06)",
            customdata=window_df["pct_from_start"],
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Close: $%{y:,.2f} (%{customdata:+.2f}% vs start)"
                "<extra></extra>"
            ),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=window_df["trade_date"],
            y=window_df["ma_7d"],
            mode="lines",
            name="7-Day Moving Avg (USD)",
            line=dict(color="#4f46e5", width=2.2, dash="dash"),
            hovertemplate="<b>%{x}</b><br>7-Day MA: $%{y:,.2f}<extra></extra>",
        )
    )

    min_p = float(window_df["close_usd"].min())
    max_p = float(window_df["close_usd"].max())
    ma_min = float(window_df["ma_7d"].min())
    ma_max = float(window_df["ma_7d"].max())
    y_low = min(min_p, ma_min)
    y_high = max(max_p, ma_max)
    pad = (y_high - y_low) * 0.12 or y_high * 0.05

    fig.update_layout(
        margin=dict(l=4, r=4, t=42, b=4),
        height=300,
        hovermode="x unified",
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        yaxis=dict(
            title="Price (USD)",
            tickprefix="$",
            range=[max(0.0, y_low - pad), y_high + pad],
            gridcolor="rgba(148, 163, 184, 0.20)",
            zeroline=False,
            fixedrange=True,
            tickfont=dict(size=11),
        ),
        xaxis=dict(
            title="",
            showgrid=False,
            fixedrange=True,
            tickfont=dict(size=11),
        ),
    )
    return fig


def build_volume_figure(
    window_df: pd.DataFrame, symbol: str, avg_vol: float
) -> go.Figure:
    """Plot daily volume in coin units with period average shown cleanly in top legend."""
    colors = [
        "#4f46e5" if v >= avg_vol else "rgba(148, 163, 184, 0.55)"
        for v in window_df["volume_units"]
    ]
    avg_label = f"Period Avg: {format_units(avg_vol, symbol)}"

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=window_df["trade_date"],
            y=window_df["volume_units"],
            name=f"Daily Volume ({symbol})",
            marker_color=colors,
            hovertemplate=f"<b>%{{x}}</b><br>Volume: %{{y:,.2f}} {symbol}<extra></extra>",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=[window_df["trade_date"].iloc[0], window_df["trade_date"].iloc[-1]],
            y=[avg_vol, avg_vol],
            mode="lines",
            name=avg_label,
            line=dict(color="#d97706", width=2.2, dash="dash"),
            hovertemplate=f"<b>{avg_label}</b><extra></extra>",
        )
    )

    fig.update_layout(
        margin=dict(l=4, r=4, t=42, b=4),
        height=300,
        hovermode="x unified",
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        yaxis=dict(
            title=f"Volume ({symbol})",
            gridcolor="rgba(148, 163, 184, 0.20)",
            zeroline=True,
            zerolinecolor="rgba(148, 163, 184, 0.25)",
            fixedrange=True,
            tickfont=dict(size=11),
        ),
        xaxis=dict(
            title="",
            showgrid=False,
            fixedrange=True,
            tickfont=dict(size=11),
        ),
    )
    return fig


def build_comparison_figure(
    merged_df: pd.DataFrame, meta_a: dict, meta_b: dict
) -> go.Figure:
    """Plot two coins normalized to 0.00% on the exact same start date."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=merged_df["trade_date"],
            y=merged_df["pct_a"],
            mode="lines+markers",
            name=f"{meta_a['name']} ({meta_a['symbol']})",
            line=dict(color="#4f46e5", width=2.8),
            marker=dict(size=5),
            customdata=merged_df["close_usd_a"],
            hovertemplate=(
                f"<b>{meta_a['symbol']}</b>: %{{y:+.2f}}% "
                "($%{customdata:,.2f})<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=merged_df["trade_date"],
            y=merged_df["pct_b"],
            mode="lines+markers",
            name=f"{meta_b['name']} ({meta_b['symbol']})",
            line=dict(color="#0891b2", width=2.8),
            marker=dict(size=5),
            customdata=merged_df["close_usd_b"],
            hovertemplate=(
                f"<b>{meta_b['symbol']}</b>: %{{y:+.2f}}% "
                "($%{customdata:,.2f})<extra></extra>"
            ),
        )
    )

    fig.add_hline(y=0, line_dash="dot", line_color="rgba(100, 116, 139, 0.65)")
    fig.update_layout(
        margin=dict(l=4, r=4, t=42, b=4),
        height=320,
        hovermode="x unified",
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        yaxis=dict(
            title="% Change from Start Date",
            ticksuffix="%",
            gridcolor="rgba(148, 163, 184, 0.20)",
            zeroline=False,
            fixedrange=True,
            tickfont=dict(size=11),
        ),
        xaxis=dict(
            title="",
            showgrid=False,
            fixedrange=True,
            tickfont=dict(size=11),
        ),
    )
    return fig
