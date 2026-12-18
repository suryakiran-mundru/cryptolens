"""Fast, cached cryptocurrency API client (CoinGecko + Coinbase Exchange live fallback)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests
import streamlit as st

from src.coinbase_client import CoinbaseAPIError, fetch_coinbase_daily_candles
from src.config import (
    API_TIMEOUT_SECONDS,
    COINS_BY_ID,
    HISTORY_CACHE_TTL_SECONDS,
    HISTORY_LOOKBACK_DAYS,
    MARKET_CACHE_TTL_SECONDS,
    POPULAR_COINS,
)
from src.database import DatabaseError, MarketRepository, resolve_secret

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
COINBASE_BASE = "https://api.exchange.coinbase.com"

_HTTP = requests.Session()
_HTTP.headers.update({"Accept": "application/json", "User-Agent": "CryptoLens/3.0"})


class MarketAPIError(RuntimeError):
    """Raised when live cryptocurrency market data cannot be retrieved."""


def _coingecko_headers() -> dict[str, str]:
    api_key = resolve_secret("COINGECKO_API_KEY")
    if api_key:
        return {"x-cg-demo-api-key": api_key}
    return {}


def _fetch_coinbase_overview_live() -> tuple[list[dict[str, Any]], str]:
    """Live fallback using Coinbase Exchange 24h stats when CoinGecko is rate-limited."""
    rows: list[dict[str, Any]] = []
    for idx, coin in enumerate(POPULAR_COINS, start=1):
        pid = coin.get("coinbase_product_id")
        if not pid:
            continue
        try:
            resp = _HTTP.get(
                f"{COINBASE_BASE}/products/{pid}/stats",
                timeout=API_TIMEOUT_SECONDS,
            )
            if resp.status_code != 200:
                continue
            stats = resp.json()
            open_p = float(stats.get("open") or 0)
            last_p = float(stats.get("last") or 0)
            vol_units = float(stats.get("volume") or 0)
            if last_p <= 0:
                continue
            chg_24h = ((last_p - open_p) / open_p * 100.0) if open_p > 0 else 0.0
            rows.append(
                {
                    "id": coin["id"],
                    "symbol": coin["symbol"],
                    "name": coin["name"],
                    "market_cap_rank": idx,
                    "current_price": last_p,
                    "price_change_percentage_24h": chg_24h,
                    "market_cap": None,
                    "total_volume": vol_units * last_p,
                }
            )
        except Exception:
            continue

    if not rows:
        raise MarketAPIError(
            "Unable to reach live cryptocurrency market APIs right now. Please try again shortly."
        )
    return rows, "Coinbase Exchange (Live)"


@st.cache_data(ttl=MARKET_CACHE_TTL_SECONDS, show_spinner=False)
def fetch_market_overview() -> dict[str, Any]:
    """Fetch current prices, 24h changes, market cap, and 24h volume for curated popular coins."""
    ids_param = ",".join(c["id"] for c in POPULAR_COINS)
    fetched_at = datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC")

    try:
        resp = _HTTP.get(
            f"{COINGECKO_BASE}/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ids_param,
                "order": "market_cap_desc",
                "per_page": len(POPULAR_COINS),
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "24h",
            },
            headers=_coingecko_headers(),
            timeout=API_TIMEOUT_SECONDS,
        )
        if resp.status_code == 200:
            raw = resp.json()
            if isinstance(raw, list) and len(raw) > 0:
                coins = [
                    {
                        "id": str(c.get("id", "")),
                        "symbol": str(c.get("symbol", "")).upper(),
                        "name": str(c.get("name", "")),
                        "market_cap_rank": c.get("market_cap_rank"),
                        "current_price": float(c.get("current_price") or 0),
                        "price_change_percentage_24h": float(
                            c.get("price_change_percentage_24h") or 0
                        ),
                        "market_cap": (
                            float(c["market_cap"])
                            if c.get("market_cap") is not None
                            else None
                        ),
                        "total_volume": float(c.get("total_volume") or 0),
                    }
                    for c in raw
                    if c.get("current_price") is not None
                ]
                if coins:
                    return {
                        "coins": coins,
                        "source": "CoinGecko (Live)",
                        "updated_at": fetched_at,
                    }
    except requests.RequestException:
        pass

    coins, source = _fetch_coinbase_overview_live()
    return {
        "coins": coins,
        "source": source,
        "updated_at": fetched_at,
    }


def _normalize_coingecko_history(
    prices: list[list[float]],
    volumes: list[list[float]],
) -> pd.DataFrame:
    """Convert CoinGecko [timestamp_ms, value] arrays into daily UTC DataFrame."""
    by_date: dict[str, dict[str, Any]] = {}

    for item in prices:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        ts_ms, price = int(item[0]), float(item[1])
        if price <= 0:
            continue
        d_str = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).date().isoformat()
        existing = by_date.get(d_str)
        if not existing or ts_ms >= existing["ts_ms"]:
            by_date[d_str] = {
                "ts_ms": ts_ms,
                "trade_date": d_str,
                "close_usd": price,
                "volume_usd": existing["volume_usd"] if existing else 0.0,
            }

    for item in volumes:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        ts_ms, vol_usd = int(item[0]), float(item[1])
        d_str = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).date().isoformat()
        if d_str in by_date and vol_usd >= 0:
            by_date[d_str]["volume_usd"] = vol_usd

    ordered = [by_date[k] for k in sorted(by_date.keys())]
    if len(ordered) < 2:
        raise MarketAPIError("Not enough historical price data returned for this cryptocurrency.")

    df = pd.DataFrame(ordered)[["trade_date", "close_usd", "volume_usd"]]
    df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
    return df


def _persist_coinbase_candles_safely(candles: list[dict[str, Any]]) -> None:
    try:
        repo = MarketRepository()
        repo.init_schema()
        repo.upsert_candles(candles)
    except Exception:
        pass


def _load_db_history_safely(product_id: str, lookback_days: int) -> pd.DataFrame | None:
    if not product_id:
        return None
    try:
        repo = MarketRepository()
        repo.init_schema()
        db_df = repo.get_coin_history(product_id, limit_days=lookback_days)
        if len(db_df) >= 2:
            out = pd.DataFrame(
                {
                    "trade_date": db_df["trade_date"],
                    "close_usd": db_df["close_usd"].astype(float),
                    "volume_usd": (db_df["volume_units"] * db_df["close_usd"]).astype(float),
                }
            )
            return out
    except DatabaseError:
        pass
    except Exception:
        pass
    return None


@st.cache_data(ttl=HISTORY_CACHE_TTL_SECONDS, show_spinner=False)
def fetch_coin_history(
    coin_id: str,
    lookback_days: int = HISTORY_LOOKBACK_DAYS,
) -> dict[str, Any]:
    """Fetch cached daily historical price (USD) and trading volume (USD) for one coin.

    Order of live sources:
    1. CoinGecko daily market_chart
    2. Coinbase Exchange daily candles (for supported USD pairs, persisted to DB)
    3. Stored database backup if both live APIs are temporarily unreachable
    """
    coin_meta = COINS_BY_ID.get(coin_id)
    if not coin_meta:
        raise MarketAPIError(f"Unsupported cryptocurrency: {coin_id}")

    fetched_at = datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC")

    # 1. Primary live API: CoinGecko
    try:
        resp = _HTTP.get(
            f"{COINGECKO_BASE}/coins/{coin_id}/market_chart",
            params={
                "vs_currency": "usd",
                "days": lookback_days,
                "interval": "daily",
            },
            headers=_coingecko_headers(),
            timeout=API_TIMEOUT_SECONDS,
        )
        if resp.status_code == 200:
            payload = resp.json()
            prices = payload.get("prices") or []
            vols = payload.get("total_volumes") or []
            df = _normalize_coingecko_history(prices, vols)
            return {
                "df": df,
                "source": "CoinGecko (Live)",
                "updated_at": fetched_at,
            }
    except (requests.RequestException, ValueError, MarketAPIError):
        pass

    # 2. Secondary live API: Coinbase Exchange
    pid = coin_meta.get("coinbase_product_id", "")
    if pid:
        try:
            candles = fetch_coinbase_daily_candles(
                product_id=pid,
                coin_symbol=coin_meta["symbol"],
                lookback_days=lookback_days,
            )
            _persist_coinbase_candles_safely(candles)
            cb_df = pd.DataFrame(candles)
            cb_df["trade_date"] = pd.to_datetime(cb_df["trade_date"]).dt.date
            cb_df["close_usd"] = cb_df["close_usd"].astype(float)
            cb_df["volume_usd"] = (
                cb_df["volume_units"].astype(float) * cb_df["close_usd"]
            )
            return {
                "df": cb_df[["trade_date", "close_usd", "volume_usd"]]
                .sort_values("trade_date")
                .reset_index(drop=True),
                "source": f"Coinbase Exchange ({pid})",
                "updated_at": fetched_at,
            }
        except CoinbaseAPIError:
            pass

    # 3. Database stored history if live APIs are unreachable
    db_df = _load_db_history_safely(pid, lookback_days)
    if db_df is not None:
        return {
            "df": db_df,
            "source": "Stored Database Backup",
            "updated_at": fetched_at,
        }

    raise MarketAPIError(
        f"Unable to load historical market data for {coin_meta['name']} ({coin_meta['symbol']}) right now. Please try again shortly."
    )
