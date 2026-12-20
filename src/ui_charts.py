"""Clean light fintech UI card renderers, coin logos, area sparklines, and Plotly charts."""

from __future__ import annotations

import html
import uuid
from typing import Any

import pandas as pd
import plotly.graph_objects as go

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}

_BG_TRANSPARENT = "rgba(0,0,0,0)"
_GRID_COLOR = "#E2E8F0"
_TEXT_DARK = "#0F172A"
_TEXT_MUTED = "#64748B"
_ACCENT_BLUE = "#2563EB"
_ACCENT_CYAN = "#0284C7"
_GREEN = "#10B981"
_RED = "#EF4444"
_AMBER = "#D97706"


def render_coin_logo_html(
    logo_url: str | None,
    symbol: str,
    name: str = "",
    size: int = 26,
) -> str:
    """Render crisp circular cryptocurrency logo with clean initial-badge fallback."""
    safe_sym = html.escape((symbol or "?")[:4].upper())
    safe_alt = html.escape(name or safe_sym)
    fallback_svg = (
        f"data:image/svg+xml;utf8,"
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{size}' height='{size}' viewBox='0 0 32 32'>"
        f"<circle cx='16' cy='16' r='16' fill='%23EFF6FF'/>"
        f"<text x='16' y='20' text-anchor='middle' font-size='11' font-family='Arial' font-weight='bold' fill='%232563EB'>{safe_sym[:3]}</text>"
        f"</svg>"
    )
    src = html.escape(logo_url) if logo_url else fallback_svg
    return (
        f'<img src="{src}" alt="{safe_alt} logo" width="{size}" height="{size}" '
        f'loading="lazy" '
        f'onerror="this.onerror=null;this.src=\'{fallback_svg}\';" '
        f'style="width:{size}px;height:{size}px;border-radius:50%;object-fit:cover;'
        f'vertical-align:middle;flex-shrink:0;background:#F1F5F9;border:1px solid #E2E8F0;" />'
    )


def render_sparkline_svg(
    prices: list[float] | None,
    is_positive: bool | None = None,
    width: int = 220,
    height: int = 64,
    fill_area: bool = True,
) -> str:
    """Lightweight inline SVG 7-day price chart with soft gradient fill beneath the line."""
    if not prices or len(prices) < 2:
        return '<span class="cl-muted">Chart unavailable</span>'

    pts = [float(p) for p in prices if p is not None]
    if len(pts) < 2:
        return '<span class="cl-muted">Chart unavailable</span>'

    if len(pts) > 28:
        step = max(1, len(pts) // 28)
        pts = pts[::step] + [pts[-1]]

    mn, mx = min(pts), max(pts)
    span = mx - mn or 1.0
    coords: list[str] = []
    for i, val in enumerate(pts):
        x = (i / (len(pts) - 1)) * width
        y = height - 6 - ((val - mn) / span) * (height - 12)
        coords.append(f"{x:.1f},{y:.1f}")

    up = (pts[-1] >= pts[0]) if is_positive is None else is_positive
    stroke = _GREEN if up else _RED
    grad_id = f"sp_{uuid.uuid4().hex[:8]}"
    poly_pts = " ".join(coords)

    area_markup = ""
    if fill_area:
        area_pts = f"0,{height} {poly_pts} {width},{height}"
        area_markup = (
            f'<defs>'
            f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{stroke}" stop-opacity="0.24"/>'
            f'<stop offset="100%" stop-color="{stroke}" stop-opacity="0.01"/>'
            f'</linearGradient>'
            f'</defs>'
            f'<polygon points="{area_pts}" fill="url(#{grad_id})" />'
        )

    return (
        f'<svg viewBox="0 0 {width} {height}" '
        f'style="width:100%;height:{height}px;display:block;" '
        f'preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="7-day price trend">'
        f'{area_markup}'
        f'<polyline fill="none" stroke="{stroke}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" points="{poly_pts}" />'
        "</svg>"
    )


def render_pct_pill_html(pct: float | None) -> str:
    """Render soft green/red trend pill (`↗ 1.45%` or `↘ 1.84%`) matching reference UI."""
    if pct is None:
        return '<span class="cl-pill cl-pill-neutral">—</span>'
    val = float(pct)
    is_up = val >= 0
    cls = "cl-pill-pos" if is_up else "cl-pill-neg"
    arrow = "↗" if is_up else "↘"
    return f'<span class="cl-pill {cls}">{arrow} {abs(val):.2f}%</span>'


def render_kpi_grid_html(cards: list[dict[str, str]]) -> str:
    """Render 4-column (2x2 on tablet/mobile) rounded fintech KPI cards with optional coin logos."""
    parts: list[str] = ['<div class="cl-kpi-grid">']
    for c in cards:
        tone_class = {
            "pos": "cl-pill-pos",
            "neg": "cl-pill-neg",
            "neutral": "cl-pill-neutral",
        }.get(c.get("badge_tone", "neutral"), "cl-pill-neutral")

        logo_html = ""
        if c.get("logo") or c.get("symbol"):
            logo_html = render_coin_logo_html(
                c.get("logo"), c.get("symbol", ""), c.get("title", ""), size=20
            )

        parts.append(
            '<div class="cl-kpi-card">'
            f'<div class="cl-kpi-title" style="display:flex;align-items:center;gap:6px;">'
            f'{logo_html}<span>{html.escape(c["title"])}</span></div>'
            f'<div class="cl-kpi-value">{html.escape(c["value"])}</div>'
            f'<div class="cl-pill {tone_class}">{html.escape(c["badge_text"])}</div>'
            f'<div class="cl-kpi-sub">{html.escape(c["subtitle"])}</div>'
            "</div>"
        )
    parts.append("</div>")
    return "".join(parts)


def render_comparison_cards_html(
    coin_a: dict[str, Any],
    coin_b: dict[str, Any],
    period_label: str | int,
) -> str:
    """Render clean side-by-side comparison cards for Coin A and Coin B with logos."""
    period_str = (
        f"{period_label} Days" if isinstance(period_label, int) else str(period_label)
    )

    def _card(coin: dict[str, Any], border_color: str) -> str:
        tone = "cl-pill-pos" if coin["pct_change"] >= 0 else "cl-pill-neg"
        arrow = "↗" if coin["pct_change"] >= 0 else "↘"
        logo_html = render_coin_logo_html(
            coin.get("logo"),
            coin.get("symbol", ""),
            coin.get("label", ""),
            size=24,
        )
        return (
            f'<div class="cl-cmp-card" style="border-top: 3px solid {border_color};">'
            '<div class="cl-cmp-head">'
            f'<span class="cl-cmp-name" style="display:flex;align-items:center;gap:8px;">'
            f'{logo_html}<span>{html.escape(coin["label"])}</span></span>'
            f'<span class="cl-pill {tone}">{arrow} {coin["pct_change"]:+.2f}%</span>'
            "</div>"
            '<div class="cl-cmp-rows">'
            f'<div><span>Starting Price</span><strong>{html.escape(coin["start_price"])}</strong></div>'
            f'<div><span>Current Price</span><strong>{html.escape(coin["current_price"])}</strong></div>'
            f'<div><span>Time Period</span><strong>{html.escape(period_str)}</strong></div>'
            f'<div><span>Normalized Start</span><strong>0.00%</strong></div>'
            "</div>"
            "</div>"
        )

    return (
        '<div class="cl-cmp-grid">'
        + _card(coin_a, _ACCENT_BLUE)
        + _card(coin_b, _ACCENT_CYAN)
        + "</div>"
    )


def _base_layout(
    height: int,
    y_title: str,
    y_prefix: str = "",
    y_suffix: str = "",
) -> dict[str, Any]:
    return dict(
        height=height,
        margin=dict(l=8, r=8, t=34, b=8),
        hovermode="x unified",
        dragmode=False,
        paper_bgcolor=_BG_TRANSPARENT,
        plot_bgcolor=_BG_TRANSPARENT,
        font=dict(color=_TEXT_DARK, size=12),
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


def build_price_chart(
    series_df: pd.DataFrame,
    coin_name: str,
    is_positive: bool,
    currency_symbol: str = "$",
) -> go.Figure:
    """Interactive historical price line chart in the selected currency."""
    line_color = _GREEN if is_positive else _RED
    fill_color = "rgba(16, 185, 129, 0.10)" if is_positive else "rgba(239, 68, 68, 0.10)"

    y_col = "close_converted" if "close_converted" in series_df.columns else "close_usd"
    prices = series_df[y_col].astype(float)
    y_min = float(prices.min())
    y_max = float(prices.max())
    pad = (y_max - y_min) * 0.12 or y_max * 0.05

    safe_sym = html.escape(currency_symbol)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=series_df["trade_date"],
            y=prices,
            mode="lines+markers",
            name=f"{coin_name} Price",
            line=dict(color=line_color, width=2.6),
            marker=dict(size=5),
            fill="tozeroy",
            fillcolor=fill_color,
            customdata=series_df["pct_from_start"],
            hovertemplate=(
                "<b>%{x}</b><br>"
                f"Price: {safe_sym}%{{y:,.4f}} (%{{customdata:+.2f}}%)"
                "<extra></extra>"
            ),
        )
    )
    layout = _base_layout(height=320, y_title=f"Price ({currency_symbol.strip()})", y_prefix=currency_symbol)
    layout["yaxis"]["range"] = [max(0.0, y_min - pad), y_max + pad]
    layout["showlegend"] = False
    fig.update_layout(**layout)
    return fig


def build_daily_returns_chart(series_df: pd.DataFrame) -> go.Figure:
    """Interactive bar chart of daily percentage returns."""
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
            line=dict(color=_ACCENT_BLUE, width=2.4),
            marker=dict(size=5),
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.08)",
            hovertemplate="<b>%{x}</b><br>Vs Period Mean: %{y:+.2f}%<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color=_TEXT_MUTED, opacity=0.6)
    layout = _base_layout(height=300, y_title="Fluctuation (%)", y_suffix="%")
    layout["showlegend"] = False
    fig.update_layout(**layout)
    return fig


def build_volume_chart(
    series_df: pd.DataFrame,
    average_volume: float,
    previous_7d_avg: float,
    currency_symbol: str = "$",
) -> go.Figure:
    """Interactive bar chart of daily trading volume in the selected currency."""
    y_col = "volume_converted" if "volume_converted" in series_df.columns else "volume_usd"
    colors = [
        _ACCENT_BLUE if bool(above) else "#CBD5E1"
        for above in series_df["above_avg"]
    ]
    safe_sym = html.escape(currency_symbol)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=series_df["trade_date"],
            y=series_df[y_col],
            name="Daily Trading Volume",
            marker_color=colors,
            hovertemplate=f"<b>%{{x}}</b><br>Volume: {safe_sym}%{{y:,.0f}}<extra></extra>",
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
            hovertemplate=f"<b>Period Avg: {safe_sym}%{{y:,.0f}}</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_ends,
            y=[previous_7d_avg, previous_7d_avg],
            mode="lines",
            name="Previous 7-Day Average",
            line=dict(color=_AMBER, width=2.0, dash="dot"),
            hovertemplate=f"<b>Previous 7D Avg: {safe_sym}%{{y:,.0f}}</b><extra></extra>",
        )
    )

    layout = _base_layout(
        height=330,
        y_title=f"Trading Volume ({currency_symbol.strip()})",
        y_prefix=currency_symbol,
    )
    fig.update_layout(**layout)
    return fig


def build_comparison_chart(
    merged_df: pd.DataFrame,
    label_a: str,
    label_b: str,
    currency_symbol: str = "$",
) -> go.Figure:
    """Interactive normalized percentage comparison chart starting both coins at 0.00%."""
    col_a = "close_converted_a" if "close_converted_a" in merged_df.columns else "close_usd_a"
    col_b = "close_converted_b" if "close_converted_b" in merged_df.columns else "close_usd_b"
    safe_sym = html.escape(currency_symbol)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=merged_df["trade_date"],
            y=merged_df["pct_a"],
            mode="lines+markers",
            name=label_a,
            line=dict(color=_ACCENT_BLUE, width=2.8),
            marker=dict(size=5),
            customdata=merged_df[col_a],
            hovertemplate=(
                f"<b>{html.escape(label_a)}</b>: %{{y:+.2f}}% "
                f"({safe_sym}%{{customdata:,.4f}})<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=merged_df["trade_date"],
            y=merged_df["pct_b"],
            mode="lines+markers",
            name=label_b,
            line=dict(color=_GREEN, width=2.8),
            marker=dict(size=5),
            customdata=merged_df[col_b],
            hovertemplate=(
                f"<b>{html.escape(label_b)}</b>: %{{y:+.2f}}% "
                f"({safe_sym}%{{customdata:,.4f}})<extra></extra>"
            ),
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color=_TEXT_MUTED, opacity=0.65)
    layout = _base_layout(height=340, y_title="% Change from Start Date", y_suffix="%")
    fig.update_layout(**layout)
    return fig
