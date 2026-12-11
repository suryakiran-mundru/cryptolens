"""High-clarity Plotly figures and HTML card helpers for CryptoLens."""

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
    """Render a clean, unambiguous KPI card without misleading default arrows.

    badge_tone: 'pos' | 'neg' | 'neutral'
    """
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
        margin=dict(l=8, r=8, t=44, b=8),
        height=330,
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="left",
            x=0,
            font=dict(size=12),
        ),
        yaxis=dict(
            title="Price (USD)",
            tickprefix="$",
            range=[max(0.0, y_low - pad), y_high + pad],
            gridcolor="rgba(148, 163, 184, 0.20)",
            zeroline=False,
        ),
        xaxis=dict(
            title="",
            showgrid=False,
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

    # Plot period average as a clean dashed legend trace (never overlaps bars!)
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
        margin=dict(l=8, r=8, t=44, b=8),
        height=330,
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="left",
            x=0,
            font=dict(size=12),
        ),
        yaxis=dict(
            title=f"Volume ({symbol})",
            gridcolor="rgba(148, 163, 184, 0.20)",
            zeroline=True,
            zerolinecolor="rgba(148, 163, 184, 0.25)",
        ),
        xaxis=dict(
            title="",
            showgrid=False,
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
        margin=dict(l=8, r=8, t=44, b=8),
        height=350,
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="left",
            x=0,
            font=dict(size=12),
        ),
        yaxis=dict(
            title="% Change from Start Date",
            ticksuffix="%",
            gridcolor="rgba(148, 163, 184, 0.20)",
            zeroline=False,
        ),
        xaxis=dict(
            title="",
            showgrid=False,
        ),
    )
    return fig
