"""Dark fintech UI card renderers and lightweight Plotly chart builders for CryptoLens."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}

_BG_TRANSPARENT = "rgba(0,0,0,0)"
_GRID_COLOR = "rgba(148, 163, 184, 0.14)"
_TEXT_LIGHT = "#F8FAFC"
_TEXT_MUTED = "#94A3B8"
_ACCENT_BLUE = "#3B82F6"
_ACCENT_CYAN = "#38BDF8"
_GREEN = "#10B981"
_RED = "#EF4444"
_AMBER = "#F59E0B"


def render_kpi_grid_html(cards: list[dict[str, str]]) -> str:
    """Render 4-column (2x2 on tablet/mobile) rounded fintech KPI cards."""
    parts: list[str] = ['<div class="cl-kpi-grid">']
    for c in cards:
        tone_class = {
            "pos": "cl-badge-pos",
            "neg": "cl-badge-neg",
            "neutral": "cl-badge-neutral",
        }.get(c.get("badge_tone", "neutral"), "cl-badge-neutral")

        parts.append(
            '<div class="cl-kpi-card">'
            f'<div class="cl-kpi-title">{html.escape(c["title"])}</div>'
            f'<div class="cl-kpi-value">{html.escape(c["value"])}</div>'
            f'<div class="cl-kpi-badge {tone_class}">{html.escape(c["badge_text"])}</div>'
            f'<div class="cl-kpi-sub">{html.escape(c["subtitle"])}</div>'
            "</div>"
        )
    parts.append("</div>")
    return "".join(parts)


def render_comparison_cards_html(
    coin_a: dict[str, Any],
    coin_b: dict[str, Any],
    period_days: int,
) -> str:
    """Render clean side-by-side comparison cards for Coin A and Coin B."""

    def _card(coin: dict[str, Any], border_color: str) -> str:
        tone = "cl-badge-pos" if coin["pct_change"] >= 0 else "cl-badge-neg"
        arrow = "▲" if coin["pct_change"] >= 0 else "▼"
        return (
            f'<div class="cl-cmp-card" style="border-top: 3px solid {border_color};">'
            '<div class="cl-cmp-head">'
            f'<span class="cl-cmp-name">{html.escape(coin["label"])}</span>'
            f'<span class="cl-kpi-badge {tone}">{arrow} {coin["pct_change"]:+.2f}%</span>'
            "</div>"
            '<div class="cl-cmp-rows">'
            f'<div><span>Starting Price</span><strong>{html.escape(coin["start_price"])}</strong></div>'
            f'<div><span>Current Price</span><strong>{html.escape(coin["current_price"])}</strong></div>'
            f'<div><span>Window</span><strong>{period_days} Days</strong></div>'
            f'<div><span>Normalized Start</span><strong>0.00%</strong></div>'
            "</div>"
            "</div>"
        )

    return (
        '<div class="cl-cmp-grid">'
        + _card(coin_a, _ACCENT_CYAN)
        + _card(coin_b, _ACCENT_BLUE)
        + "</div>"
    )


def _base_layout(height: int, y_title: str, y_prefix: str = "", y_suffix: str = "") -> dict[str, Any]:
    return dict(
        height=height,
        margin=dict(l=8, r=8, t=34, b=8),
        hovermode="x unified",
        dragmode=False,
        paper_bgcolor=_BG_TRANSPARENT,
        plot_bgcolor=_BG_TRANSPARENT,
        font=dict(color=_TEXT_LIGHT, size=12),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(color=_TEXT_MUTED, size=11),
        ),
        yaxis=dict(
            title=dict(text=y_title, font=dict(color=_TEXT_MUTED, size=11)),
            tickprefix=y_prefix,
            ticksuffix=y_suffix,
            gridcolor=_GRID_COLOR,
            zeroline=False,
            fixedrange=True,
            tickfont=dict(color=_TEXT_MUTED, size=11),
        ),
        xaxis=dict(
            title="",
            showgrid=False,
            fixedrange=True,
            tickfont=dict(color=_TEXT_MUTED, size=11),
        ),
    )


def build_price_chart(series_df: pd.DataFrame, coin_name: str, is_positive: bool) -> go.Figure:
    """Interactive historical price line chart."""
    line_color = _GREEN if is_positive else _RED
    fill_color = "rgba(16, 185, 129, 0.10)" if is_positive else "rgba(239, 68, 68, 0.10)"

    prices = series_df["close_usd"].astype(float)
    y_min = float(prices.min())
    y_max = float(prices.max())
    pad = (y_max - y_min) * 0.12 or y_max * 0.05

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=series_df["trade_date"],
            y=prices,
            mode="lines+markers",
            name=f"{coin_name} Price (USD)",
            line=dict(color=line_color, width=2.6),
            marker=dict(size=5),
            fill="tozeroy",
            fillcolor=fill_color,
            customdata=series_df["pct_from_start"],
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Price: $%{y:,.4f} (%{customdata:+.2f}%)"
                "<extra></extra>"
            ),
        )
    )
    layout = _base_layout(height=320, y_title="Price (USD)", y_prefix="$")
    layout["yaxis"]["range"] = [max(0.0, y_min - pad), y_max + pad]
    layout["showlegend"] = False
    fig.update_layout(**layout)
    return fig


def build_daily_returns_chart(series_df: pd.DataFrame) -> go.Figure:
    """Interactive bar chart of daily percentage returns (green positive, red negative)."""
    df_ret = series_df.dropna(subset=["daily_return_pct"])
    returns = df_ret["daily_return_pct"].astype(float)
    colors = [_GREEN if r >= 0 else _RED for r in returns]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df_ret["trade_date"],
            y=returns,
            name="Daily Return (%)",
            marker_color=colors,
            hovertemplate="<b>%{x}</b><br>Daily Return: %{y:+.2f}%<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color=_TEXT_MUTED, opacity=0.6)
    layout = _base_layout(height=300, y_title="Daily Return (%)", y_suffix="%")
    layout["showlegend"] = False
    fig.update_layout(**layout)
    return fig


def build_fluctuation_chart(series_df: pd.DataFrame) -> go.Figure:
    """Interactive chart showing daily price deviation (%) from period average price."""
    fluct = series_df["fluctuation_from_mean_pct"].astype(float)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=series_df["trade_date"],
            y=fluct,
            mode="lines+markers",
            name="Deviation from Period Mean (%)",
            line=dict(color=_ACCENT_CYAN, width=2.4),
            marker=dict(size=5),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.10)",
            hovertemplate="<b>%{x}</b><br>Vs Period Mean: %{y:+.2f}%<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color=_TEXT_MUTED, opacity=0.6)
    layout = _base_layout(height=300, y_title="Fluctuation (%)", y_suffix="%")
    layout["showlegend"] = False
    fig.update_layout(**layout)
    return fig


def build_volume_chart(
    series_df: pd.DataFrame, average_volume: float, previous_7d_avg: float
) -> go.Figure:
    """Interactive bar chart of daily trading volume (USD) with period and 7D averages."""
    colors = [
        _ACCENT_BLUE if bool(above) else "rgba(148, 163, 184, 0.42)"
        for above in series_df["above_avg"]
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=series_df["trade_date"],
            y=series_df["volume_usd"],
            name="Daily Trading Volume (USD)",
            marker_color=colors,
            hovertemplate="<b>%{x}</b><br>Volume: $%{y:,.0f}<extra></extra>",
        )
    )

    x_ends = [series_df["trade_date"].iloc[0], series_df["trade_date"].iloc[-1]]
    fig.add_trace(
        go.Scatter(
            x=x_ends,
            y=[average_volume, average_volume],
            mode="lines",
            name="Period Average",
            line=dict(color=_ACCENT_CYAN, width=2.2, dash="dash"),
            hovertemplate="<b>Period Avg: $%{y:,.0f}</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_ends,
            y=[previous_7d_avg, previous_7d_avg],
            mode="lines",
            name="Previous 7-Day Average",
            line=dict(color=_AMBER, width=2.0, dash="dot"),
            hovertemplate="<b>Previous 7D Avg: $%{y:,.0f}</b><extra></extra>",
        )
    )

    layout = _base_layout(height=330, y_title="Trading Volume (USD)", y_prefix="$")
    fig.update_layout(**layout)
    return fig


def build_comparison_chart(
    merged_df: pd.DataFrame, label_a: str, label_b: str
) -> go.Figure:
    """Interactive normalized percentage comparison chart starting both coins at 0.00%."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=merged_df["trade_date"],
            y=merged_df["pct_a"],
            mode="lines+markers",
            name=label_a,
            line=dict(color=_ACCENT_CYAN, width=2.8),
            marker=dict(size=5),
            customdata=merged_df["close_usd_a"],
            hovertemplate=(
                f"<b>{html.escape(label_a)}</b>: %{{y:+.2f}}% "
                "($%{customdata:,.4f})<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=merged_df["trade_date"],
            y=merged_df["pct_b"],
            mode="lines+markers",
            name=label_b,
            line=dict(color=_ACCENT_BLUE, width=2.8),
            marker=dict(size=5),
            customdata=merged_df["close_usd_b"],
            hovertemplate=(
                f"<b>{html.escape(label_b)}</b>: %{{y:+.2f}}% "
                "($%{customdata:,.4f})<extra></extra>"
            ),
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color=_TEXT_MUTED, opacity=0.65)
    layout = _base_layout(height=340, y_title="% Change from Start Date", y_suffix="%")
    fig.update_layout(**layout)
    return fig
