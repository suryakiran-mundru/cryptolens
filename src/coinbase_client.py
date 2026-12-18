"""Coinbase Exchange market data collector for daily OHLCV candles."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from src.config import API_TIMEOUT_SECONDS, HISTORY_LOOKBACK_DAYS

COINBASE_EXCHANGE_BASE_URL = "https://api.exchange.coinbase.com"
DAILY_GRANULARITY_SECONDS = 86400
REQUEST_TIMEOUT_SECONDS = API_TIMEOUT_SECONDS
DATA_SOURCE_NAME = "Coinbase Exchange"


class CoinbaseAPIError(RuntimeError):
    """Raised when Coinbase Exchange market data cannot be retrieved or parsed."""


def parse_coinbase_candles(
    raw_candles: Any,
    product_id: str,
    coin_symbol: str,
    fetched_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Normalize raw Coinbase Exchange [time, low, high, open, close, volume] rows.

    Coinbase Exchange reports `volume` in units of the base asset (e.g., BTC, ETH, SOL).
    """
    if not isinstance(raw_candles, list) or len(raw_candles) == 0:
        raise CoinbaseAPIError(f"Coinbase Exchange returned no candle data for {product_id}.")

    sync_ts = (fetched_at or datetime.now(timezone.utc)).replace(tzinfo=None)
    by_date: dict[str, dict[str, Any]] = {}

    for row in raw_candles:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        try:
            epoch_s = int(row[0])
            low_usd = float(row[1])
            high_usd = float(row[2])
            open_usd = float(row[3])
            close_usd = float(row[4])
            volume_units = float(row[5])
        except (TypeError, ValueError):
            continue

        if close_usd <= 0 or volume_units < 0:
            continue

        trade_date = datetime.fromtimestamp(epoch_s, tz=timezone.utc).date().isoformat()
        by_date[trade_date] = {
            "product_id": product_id,
            "coin_symbol": coin_symbol,
            "trade_date": trade_date,
            "open_usd": open_usd,
            "high_usd": high_usd,
            "low_usd": low_usd,
            "close_usd": close_usd,
            "volume_units": volume_units,
            "source": DATA_SOURCE_NAME,
            "fetched_at": sync_ts.isoformat(timespec="seconds"),
        }

    records = [by_date[k] for k in sorted(by_date.keys())]
    if len(records) < 2:
        raise CoinbaseAPIError(
            f"Not enough valid daily candles returned by Coinbase Exchange for {product_id}."
        )
    return records


def fetch_coinbase_daily_candles(
    product_id: str,
    coin_symbol: str,
    lookback_days: int = HISTORY_LOOKBACK_DAYS,
) -> list[dict[str, Any]]:
    """Fetch historical daily OHLCV candles from Coinbase Exchange public API."""
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=lookback_days)

    url = f"{COINBASE_EXCHANGE_BASE_URL}/products/{product_id}/candles"
    params = {
        "granularity": DAILY_GRANULARITY_SECONDS,
        "start": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    headers = {
        "Accept": "application/json",
        "User-Agent": "CryptoLens-Streamlit/1.0",
    }

    try:
        resp = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise CoinbaseAPIError(
            f"Coinbase Exchange request timed out for {product_id}. Please try again."
        ) from exc
    except requests.RequestException as exc:
        raise CoinbaseAPIError(
            f"Unable to reach Coinbase Exchange for {product_id}: {exc}"
        ) from exc

    if resp.status_code == 429:
        raise CoinbaseAPIError(
            "Coinbase Exchange rate limit reached (HTTP 429). Wait a moment and retry."
        )
    if resp.status_code != 200:
        raise CoinbaseAPIError(
            f"Coinbase Exchange returned HTTP {resp.status_code} for {product_id}."
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        raise CoinbaseAPIError(
            f"Invalid JSON returned by Coinbase Exchange for {product_id}."
        ) from exc

    return parse_coinbase_candles(payload, product_id=product_id, coin_symbol=coin_symbol)
