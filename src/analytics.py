"""Vectorized Pandas & NumPy market analytics calculations with custom date-range and FX support."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd


def _prepare_sorted_history(df: pd.DataFrame) -> pd.DataFrame:
    """Validate, sort chronologically, and deduplicate daily history."""
    if df is None or df.empty or len(df) < 2:
        raise ValueError("Not enough historical data points to calculate market metrics.")

    work = df.copy()
    work["trade_date"] = pd.to_datetime(work["trade_date"]).dt.date
    work["close_usd"] = pd.to_numeric(work["close_usd"], errors="coerce")
    if "volume_usd" not in work.columns and "volume_units" in work.columns:
        work["volume_usd"] = (
            pd.to_numeric(work["volume_units"], errors="coerce") * work["close_usd"]
        )
    work["volume_usd"] = pd.to_numeric(work["volume_usd"], errors="coerce").fillna(0.0)
    work = work.dropna(subset=["trade_date", "close_usd"])
    work = work[work["close_usd"] > 0]
    work = (
        work.sort_values("trade_date", ascending=True)
        .drop_duplicates(subset=["trade_date"], keep="last")
        .reset_index(drop=True)
    )
    if len(work) < 2:
        raise ValueError("Not enough valid historical prices to calculate market metrics.")
    return work


def slice_window(
    df: pd.DataFrame,
    period_days: int = 30,
    start_date: date | None = None,
    end_date: date | None = None,
) -> pd.DataFrame:
    """Slice historical DataFrame to a 7D/30D window or custom [start_date, end_date] range."""
    work = _prepare_sorted_history(df)

    if start_date is not None and end_date is not None:
        if start_date >= end_date:
            raise ValueError("Custom Start Date must be earlier than End Date.")
        sliced = work[
            (work["trade_date"] >= start_date) & (work["trade_date"] <= end_date)
        ].copy()
        if len(sliced) < 2:
            raise ValueError(
                f"Not enough historical records between {start_date} and {end_date}. Try a wider date range."
            )
        return sliced.reset_index(drop=True)

    latest_date: date = work["trade_date"].iloc[-1]
    cutoff = latest_date - timedelta(days=period_days)
    sliced = work[work["trade_date"] >= cutoff].copy()
    if len(sliced) < 2:
        sliced = work.tail(min(len(work), period_days + 1)).copy()
    return sliced.reset_index(drop=True)


def compute_price_analysis(
    df: pd.DataFrame,
    period_days: int = 30,
    fx_rate: float = 1.0,
    live_price_usd: float | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Calculate starting price, latest/current price, high, low, and % change in target currency."""
    window = slice_window(df, period_days=period_days, start_date=start_date, end_date=end_date)
    prices_usd = window["close_usd"].to_numpy(dtype=float).copy()

    # Apply live price only when the window extends up to the latest available date
    latest_avail = pd.to_datetime(df["trade_date"]).dt.date.max()
    use_live = (
        live_price_usd is not None
        and live_price_usd > 0
        and (end_date is None or end_date >= latest_avail)
    )
    if use_live:
        prices_usd[-1] = float(live_price_usd)

    prices = prices_usd * float(fx_rate)
    window["close_converted"] = prices

    starting_price = float(prices[0])
    current_price = float(prices[-1])
    highest_price = float(np.max(prices))
    lowest_price = float(np.min(prices))
    price_change = current_price - starting_price
    percentage_change = (
        ((current_price - starting_price) / starting_price) * 100.0
        if starting_price > 0
        else 0.0
    )

    window["pct_from_start"] = ((prices - starting_price) / starting_price) * 100.0
    actual_days = max(1, (window["trade_date"].iloc[-1] - window["trade_date"].iloc[0]).days)

    return {
        "period_days": actual_days,
        "start_date": window["trade_date"].iloc[0],
        "end_date": window["trade_date"].iloc[-1],
        "starting_price": starting_price,
        "current_price": current_price,
        "highest_price": highest_price,
        "lowest_price": lowest_price,
        "price_change": price_change,
        "price_change_usd": float(prices_usd[-1] - prices_usd[0]),
        "percentage_change": float(percentage_change),
        "uses_live_price": bool(use_live),
        "series_df": window,
    }


def classify_volatility(volatility_pct: float) -> dict[str, str]:
    """Return beginner-friendly volatility classification and plain-English explanation."""
    if volatility_pct < 2.0:
        return {
            "level": "Low Volatility",
            "tone": "pos",
            "explanation": "Historical prices experienced relatively smaller fluctuations.",
        }
    if volatility_pct < 4.5:
        return {
            "level": "Moderate Volatility",
            "tone": "neutral",
            "explanation": "Historical prices experienced typical day-to-day cryptocurrency fluctuations.",
        }
    return {
        "level": "High Volatility",
        "tone": "neg",
        "explanation": "Historical prices experienced relatively larger fluctuations.",
    }


def compute_volatility_analysis(
    df: pd.DataFrame,
    period_days: int = 30,
    fx_rate: float = 1.0,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Calculate daily returns, historical volatility (std dev), and price fluctuation series."""
    window = slice_window(df, period_days=period_days, start_date=start_date, end_date=end_date)
    prices = window["close_usd"].to_numpy(dtype=float) * float(fx_rate)

    daily_returns = np.empty_like(prices)
    daily_returns[0] = np.nan
    daily_returns[1:] = ((prices[1:] - prices[:-1]) / prices[:-1]) * 100.0

    valid_returns = daily_returns[~np.isnan(daily_returns)]
    volatility_pct = float(np.std(valid_returns, ddof=1)) if len(valid_returns) > 1 else 0.0
    max_gain_day = float(np.max(valid_returns)) if len(valid_returns) > 0 else 0.0
    max_drop_day = float(np.min(valid_returns)) if len(valid_returns) > 0 else 0.0

    mean_price = float(np.mean(prices))
    fluctuation_from_mean_pct = ((prices - mean_price) / mean_price) * 100.0

    window["daily_return_pct"] = daily_returns
    window["abs_daily_return_pct"] = np.abs(daily_returns)
    window["fluctuation_from_mean_pct"] = fluctuation_from_mean_pct

    rating = classify_volatility(volatility_pct)
    actual_days = max(1, (window["trade_date"].iloc[-1] - window["trade_date"].iloc[0]).days)

    return {
        "period_days": actual_days,
        "start_date": window["trade_date"].iloc[0],
        "end_date": window["trade_date"].iloc[-1],
        "volatility_pct": volatility_pct,
        "max_gain_day_pct": max_gain_day,
        "max_drop_day_pct": max_drop_day,
        "mean_price_converted": mean_price,
        "level": rating["level"],
        "tone": rating["tone"],
        "explanation": rating["explanation"],
        "series_df": window,
    }


def compute_volume_analysis(
    df: pd.DataFrame,
    period_days: int = 30,
    fx_rate: float = 1.0,
    live_volume_usd: float | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Calculate daily volume, period average, previous 7-day average, and Volume Ratio."""
    full_sorted = _prepare_sorted_history(df)
    window = slice_window(full_sorted, period_days=period_days, start_date=start_date, end_date=end_date)

    if start_date is None and len(window) > period_days:
        vol_df = window.iloc[-period_days:].copy().reset_index(drop=True)
    else:
        vol_df = window.copy().reset_index(drop=True)

    latest_avail = full_sorted["trade_date"].iloc[-1]
    use_live = (
        live_volume_usd is not None
        and live_volume_usd > 0
        and (end_date is None or end_date >= latest_avail)
    )

    volumes_usd = vol_df["volume_usd"].to_numpy(dtype=float).copy()
    if use_live:
        volumes_usd[-1] = float(live_volume_usd)

    volumes = volumes_usd * float(fx_rate)
    vol_df["volume_converted"] = volumes

    current_volume = float(volumes[-1])
    average_volume = float(np.mean(volumes)) if len(volumes) > 0 else 0.0

    # Previous 7-day average preceding the latest date in the selected window
    end_pos = int(
        full_sorted.index[full_sorted["trade_date"] == vol_df["trade_date"].iloc[-1]][0]
    )
    prev_start = max(0, end_pos - 7)
    prev_7_slice = (
        full_sorted["volume_usd"].iloc[prev_start:end_pos].to_numpy(dtype=float) * float(fx_rate)
    )
    if len(prev_7_slice) == 0:
        prev_7_slice = volumes
    previous_7d_avg = float(np.mean(prev_7_slice))

    volume_ratio = (current_volume / average_volume) if average_volume > 0 else 0.0
    vs_period_avg_pct = (
        ((current_volume - average_volume) / average_volume) * 100.0
        if average_volume > 0
        else 0.0
    )
    vs_prev_7d_pct = (
        ((current_volume - previous_7d_avg) / previous_7d_avg) * 100.0
        if previous_7d_avg > 0
        else 0.0
    )

    actual_days = max(1, (vol_df["trade_date"].iloc[-1] - vol_df["trade_date"].iloc[0]).days)

    if volume_ratio >= 1.25:
        ratio_explanation = (
            f"Volume Ratio is {volume_ratio:.2f}x — trading activity on the final day is notably above "
            f"the {actual_days}-day period average ({vs_period_avg_pct:+.1f}%), showing stronger market participation."
        )
    elif volume_ratio >= 0.85:
        ratio_explanation = (
            f"Volume Ratio is {volume_ratio:.2f}x — trading activity is close to "
            f"the {actual_days}-day period average ({vs_period_avg_pct:+.1f}%)."
        )
    else:
        ratio_explanation = (
            f"Volume Ratio is {volume_ratio:.2f}x — trading activity is below "
            f"the {actual_days}-day period average ({vs_period_avg_pct:+.1f}%), indicating quieter trading."
        )

    vol_df["above_avg"] = vol_df["volume_converted"] >= average_volume

    return {
        "period_days": actual_days,
        "start_date": vol_df["trade_date"].iloc[0],
        "end_date": vol_df["trade_date"].iloc[-1],
        "current_volume": current_volume,
        "average_volume": average_volume,
        "previous_7d_avg": previous_7d_avg,
        "volume_ratio": float(volume_ratio),
        "vs_period_avg_pct": float(vs_period_avg_pct),
        "vs_prev_7d_pct": float(vs_prev_7d_pct),
        "explanation": ratio_explanation,
        "uses_live_volume": bool(use_live),
        "series_df": vol_df,
    }


def compute_coin_comparison(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    symbol_a: str,
    symbol_b: str,
    period_days: int = 30,
    fx_rate: float = 1.0,
    live_price_a_usd: float | None = None,
    live_price_b_usd: float | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Normalize two coins to 0.00% on the exact same starting date and compare % returns."""
    win_a = slice_window(df_a, period_days=period_days, start_date=start_date, end_date=end_date)
    win_b = slice_window(df_b, period_days=period_days, start_date=start_date, end_date=end_date)

    merged = pd.merge(
        win_a[["trade_date", "close_usd"]],
        win_b[["trade_date", "close_usd"]],
        on="trade_date",
        how="inner",
        suffixes=("_a", "_b"),
    ).sort_values("trade_date", ascending=True)

    if len(merged) < 2:
        raise ValueError(
            f"Not enough overlapping dates to compare {symbol_a} and {symbol_b} in that period."
        )

    merged = merged.reset_index(drop=True)
    prices_a_usd = merged["close_usd_a"].to_numpy(dtype=float).copy()
    prices_b_usd = merged["close_usd_b"].to_numpy(dtype=float).copy()

    latest_avail_a = pd.to_datetime(df_a["trade_date"]).dt.date.max()
    latest_avail_b = pd.to_datetime(df_b["trade_date"]).dt.date.max()
    if (
        live_price_a_usd is not None
        and live_price_a_usd > 0
        and (end_date is None or end_date >= latest_avail_a)
    ):
        prices_a_usd[-1] = float(live_price_a_usd)
    if (
        live_price_b_usd is not None
        and live_price_b_usd > 0
        and (end_date is None or end_date >= latest_avail_b)
    ):
        prices_b_usd[-1] = float(live_price_b_usd)

    prices_a = prices_a_usd * float(fx_rate)
    prices_b = prices_b_usd * float(fx_rate)
    merged["close_converted_a"] = prices_a
    merged["close_converted_b"] = prices_b

    start_a = float(prices_a[0])
    start_b = float(prices_b[0])
    curr_a = float(prices_a[-1])
    curr_b = float(prices_b[-1])

    merged["pct_a"] = ((prices_a - start_a) / start_a) * 100.0
    merged["pct_b"] = ((prices_b - start_b) / start_b) * 100.0

    pct_change_a = float(merged["pct_a"].iloc[-1])
    pct_change_b = float(merged["pct_b"].iloc[-1])
    spread_pp = pct_change_a - pct_change_b
    actual_days = max(1, (merged["trade_date"].iloc[-1] - merged["trade_date"].iloc[0]).days)

    return {
        "symbol_a": symbol_a,
        "symbol_b": symbol_b,
        "period_days": actual_days,
        "start_date": merged["trade_date"].iloc[0],
        "end_date": merged["trade_date"].iloc[-1],
        "starting_price_a": start_a,
        "current_price_a": curr_a,
        "pct_change_a": pct_change_a,
        "starting_price_b": start_b,
        "current_price_b": curr_b,
        "pct_change_b": pct_change_b,
        "spread_pp": float(spread_pp),
        "winner_symbol": symbol_a if spread_pp >= 0 else symbol_b,
        "merged_df": merged,
    }


def format_money(value: float | None, symbol: str = "$", rate: float = 1.0) -> str:
    """Convert USD value using live FX rate and format cleanly with currency symbol."""
    if value is None or pd.isna(value):
        return "N/A"
    v = float(value) * float(rate)
    if abs(v) < 0.01 and v != 0:
        return f"{symbol}{v:,.5f}"
    if abs(v) < 1 and v != 0:
        return f"{symbol}{v:,.4f}"
    return f"{symbol}{v:,.2f}"


def format_compact_money(value: float | None, symbol: str = "$", rate: float = 1.0) -> str:
    """Convert USD value and format large market caps / volumes concisely."""
    if value is None or pd.isna(value):
        return "N/A"
    v = float(value) * float(rate)
    if abs(v) >= 1_000_000_000_000:
        return f"{symbol}{v / 1_000_000_000_000:,.2f}T"
    if abs(v) >= 1_000_000_000:
        return f"{symbol}{v / 1_000_000_000:,.2f}B"
    if abs(v) >= 1_000_000:
        return f"{symbol}{v / 1_000_000:,.2f}M"
    if abs(v) >= 1_000:
        return f"{symbol}{v:,.0f}"
    return f"{symbol}{v:,.2f}"


def format_usd(value: float | None) -> str:
    return format_money(value, symbol="$", rate=1.0)


def format_compact_usd(value: float | None) -> str:
    return format_compact_money(value, symbol="$", rate=1.0)
