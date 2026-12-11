"""Analytics calculations for CryptoLens."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pandas as pd


def prepare_period_dataframe(df: pd.DataFrame, period_days: int) -> pd.DataFrame:
    """Compute 7-day moving average and daily returns on full history, then slice window."""
    if df.empty or len(df) < 2:
        raise ValueError("Not enough historical rows to compute market metrics.")

    work = df.copy()
    work["trade_date"] = pd.to_datetime(work["trade_date"]).dt.date
    work = work.sort_values("trade_date", ascending=True).reset_index(drop=True)

    # Compute 7-day moving average before slicing so Day 1 of the window uses prior 6 days
    work["ma_7d"] = work["close_usd"].rolling(window=7, min_periods=1).mean()
    work["daily_return_pct"] = work["close_usd"].pct_change() * 100.0

    latest_date: date = work["trade_date"].iloc[-1]
    cutoff = latest_date - timedelta(days=period_days)
    sliced = work[work["trade_date"] >= cutoff].copy()
    if len(sliced) < 2:
        sliced = work.tail(min(len(work), period_days + 1)).copy()

    sliced = sliced.reset_index(drop=True)
    start_close = float(sliced["close_usd"].iloc[0])
    sliced["pct_from_start"] = (
        ((sliced["close_usd"] - start_close) / start_close) * 100.0
        if start_close > 0
        else 0.0
    )
    return sliced


def summarize_coin_metrics(window_df: pd.DataFrame, coin_symbol: str) -> dict[str, Any]:
    """Summarize key metrics for a single coin over the selected period."""
    if window_df.empty or len(window_df) < 2:
        raise ValueError("Not enough rows in window to summarize metrics.")

    first = window_df.iloc[0]
    latest = window_df.iloc[-1]

    start_close = float(first["close_usd"])
    latest_close = float(latest["close_usd"])
    change_usd = latest_close - start_close
    change_pct = ((change_usd / start_close) * 100.0) if start_close > 0 else 0.0

    returns = window_df["daily_return_pct"].dropna()
    volatility_pct = float(returns.std(ddof=1)) if len(returns) > 1 else 0.0

    return {
        "coin_symbol": coin_symbol,
        "start_date": first["trade_date"],
        "end_date": latest["trade_date"],
        "latest_close_usd": latest_close,
        "latest_ma_7d_usd": float(latest["ma_7d"]),
        "period_change_usd": change_usd,
        "period_change_pct": change_pct,
        "period_high_usd": float(window_df["high_usd"].max()),
        "period_low_usd": float(window_df["low_usd"].min()),
        "latest_volume_units": float(latest["volume_units"]),
        "avg_volume_units": float(window_df["volume_units"].mean()),
        "volatility_pct": volatility_pct,
        "source": str(latest["source"]),
        "fetched_at": str(latest["fetched_at"]),
    }


def build_comparison_dataframe(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    symbol_a: str,
    symbol_b: str,
    period_days: int,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Align two coins on shared dates and normalize both to 0.00% on the start date."""
    win_a = prepare_period_dataframe(df_a, period_days)
    win_b = prepare_period_dataframe(df_b, period_days)

    merged = pd.merge(
        win_a[["trade_date", "close_usd", "ma_7d", "volume_units"]],
        win_b[["trade_date", "close_usd", "ma_7d", "volume_units"]],
        on="trade_date",
        how="inner",
        suffixes=("_a", "_b"),
    ).sort_values("trade_date", ascending=True)

    if len(merged) < 2:
        raise ValueError(
            f"Not enough overlapping dates to compare {symbol_a} and {symbol_b}."
        )

    merged = merged.reset_index(drop=True)
    base_a = float(merged["close_usd_a"].iloc[0])
    base_b = float(merged["close_usd_b"].iloc[0])

    merged["pct_a"] = ((merged["close_usd_a"] - base_a) / base_a) * 100.0
    merged["pct_b"] = ((merged["close_usd_b"] - base_b) / base_b) * 100.0

    last = merged.iloc[-1]
    summary = {
        "symbol_a": symbol_a,
        "symbol_b": symbol_b,
        "start_date": merged["trade_date"].iloc[0],
        "end_date": last["trade_date"],
        "final_pct_a": float(last["pct_a"]),
        "final_pct_b": float(last["pct_b"]),
        "spread_pp": float(last["pct_a"] - last["pct_b"]),
    }
    return merged, summary


def inspect_date_row(window_df: pd.DataFrame, target_date: date) -> dict[str, Any] | None:
    """Return market details for a specific selected date within the window."""
    matches = window_df[window_df["trade_date"] == target_date]
    if matches.empty:
        return None
    row = matches.iloc[0]
    daily_ret = row["daily_return_pct"]
    return {
        "trade_date": row["trade_date"],
        "open_usd": float(row["open_usd"]),
        "high_usd": float(row["high_usd"]),
        "low_usd": float(row["low_usd"]),
        "close_usd": float(row["close_usd"]),
        "ma_7d": float(row["ma_7d"]),
        "volume_units": float(row["volume_units"]),
        "daily_return_pct": None if pd.isna(daily_ret) else float(daily_ret),
        "pct_from_start": float(row["pct_from_start"]),
        "source": str(row["source"]),
        "fetched_at": str(row["fetched_at"]),
    }


def format_usd(value: float) -> str:
    """Format USD currency cleanly for both high-price and sub-$100 assets."""
    if abs(value) < 1:
        return f"${value:,.4f}"
    return f"${value:,.2f}"


def format_units(value: float, symbol: str) -> str:
    """Format trading volume explicitly labeled in units of the selected coin."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:,.2f}M {symbol}"
    if value >= 1_000:
        return f"{value:,.0f} {symbol}"
    return f"{value:,.2f} {symbol}"
