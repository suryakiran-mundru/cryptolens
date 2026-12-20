"""Fast, batched, cached cryptocurrency API client (CoinGecko + concurrent Coinbase fallback)."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests
import streamlit as st

from src.coinbase_client import CoinbaseAPIError, fetch_coinbase_daily_candles
from src.config import (
    API_TIMEOUT_SECONDS,
    COINS_BY_ID,
    FRESHNESS_THRESHOLD_SECONDS,
    HISTORY_CACHE_TTL_SECONDS,
    HISTORY_LOOKBACK_DAYS,
    MARKET_CACHE_TTL_SECONDS,
    MAX_CUSTOM_LOOKBACK_DAYS,
    POPULAR_COINS,
    SEARCH_CACHE_TTL_SECONDS,
)
from src.database import DatabaseError, get_repository, resolve_secret

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
COINBASE_BASE = "https://api.exchange.coinbase.com"

_HTTP = requests.Session()
_HTTP.headers.update({"Accept": "application/json", "User-Agent": "CryptoLens/3.3"})


class MarketAPIError(RuntimeError):
    """Raised when live cryptocurrency market data cannot be retrieved."""


def _coingecko_headers() -> dict[str, str]:
    api_key = resolve_secret("COINGECKO_API_KEY")
    if api_key:
        return {"x-cg-demo-api-key": api_key}
    return {}


def _fetch_one_coinbase_stat(idx_and_coin: tuple[int, dict[str, str]]) -> dict[str, Any] | None:
    idx, coin = idx_and_coin
    pid = coin.get("coinbase_product_id")
    if not pid:
        return None
    try:
        resp = _HTTP.get(
            f"{COINBASE_BASE}/products/{pid}/stats",
            timeout=API_TIMEOUT_SECONDS,
        )
        if resp.status_code != 200:
            return None
        stats = resp.json()
        open_p = float(stats.get("open") or 0)
        last_p = float(stats.get("last") or 0)
        vol_units = float(stats.get("volume") or 0)
        if last_p <= 0:
            return None
        chg_24h = ((last_p - open_p) / open_p * 100.0) if open_p > 0 else 0.0
        return {
            "id": coin["id"],
            "symbol": coin["symbol"],
            "name": coin["name"],
            "image": coin.get("logo", ""),
            "market_cap_rank": idx,
            "current_price": last_p,
            "price_change_percentage_1h": None,
            "price_change_percentage_24h": chg_24h,
            "price_change_percentage_7d": None,
            "market_cap": None,
            "total_volume": vol_units * last_p,
            "sparkline_7d": [],
            "last_updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    except Exception:
        return None


def _fetch_coinbase_overview_live(coin_ids: tuple[str, ...]) -> tuple[list[dict[str, Any]], str]:
    """Concurrent live fallback using Coinbase Exchange /stats when CoinGecko is rate-limited."""
    targets = [
        (idx, COINS_BY_ID[cid])
        for idx, cid in enumerate(coin_ids, start=1)
        if cid in COINS_BY_ID and COINS_BY_ID[cid].get("coinbase_product_id")
    ]
    rows: list[dict[str, Any]] = []
    if targets:
        with ThreadPoolExecutor(max_workers=min(6, len(targets))) as pool:
            futures = [pool.submit(_fetch_one_coinbase_stat, item) for item in targets]
            for fut in as_completed(futures):
                res = fut.result()
                if res:
                    rows.append(res)

    rows.sort(key=lambda r: r.get("market_cap_rank") or 9999)
    if not rows:
        raise MarketAPIError(
            "Unable to reach live cryptocurrency market APIs right now. Please try again shortly."
        )
    return rows, "Coinbase Exchange (Periodic Live)"


def _format_api_timestamp(iso_str: str | None) -> str:
    if not iso_str:
        return datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M:%S UTC")
    try:
        dt = datetime.fromisoformat(str(iso_str).replace("Z", "+00:00")).astimezone(timezone.utc)
        return dt.strftime("%b %d, %Y · %H:%M:%S UTC")
    except ValueError:
        return str(iso_str)


@st.cache_data(ttl=MARKET_CACHE_TTL_SECONDS, show_spinner=False)
def fetch_batch_market_data(coin_ids: tuple[str, ...]) -> dict[str, Any]:
    """Fetch live prices, logos, 24h %, 24h volume, market cap, and 7d sparklines in ONE batch call."""
    unique_ids = tuple(dict.fromkeys(cid for cid in coin_ids if cid))
    if not unique_ids:
        unique_ids = tuple(c["id"] for c in POPULAR_COINS)

    ids_param = ",".join(unique_ids)
    now_epoch = time.time()
    fetched_at = datetime.fromtimestamp(now_epoch, tz=timezone.utc).strftime(
        "%b %d, %Y · %H:%M:%S UTC"
    )

    try:
        resp = _HTTP.get(
            f"{COINGECKO_BASE}/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ids_param,
                "order": "market_cap_desc",
                "per_page": max(len(unique_ids), 20),
                "page": 1,
                "sparkline": "true",
                "price_change_percentage": "1h,24h,7d",
            },
            headers=_coingecko_headers(),
            timeout=API_TIMEOUT_SECONDS,
        )
        if resp.status_code == 200:
            raw = resp.json()
            if isinstance(raw, list) and len(raw) > 0:
                coins = []
                latest_provider_ts = None
                for c in raw:
                    if c.get("current_price") is None:
                        continue
                    cid = str(c.get("id", ""))
                    spark = (c.get("sparkline_in_7d") or {}).get("price") or []
                    last_upd = c.get("last_updated")
                    if last_upd and (not latest_provider_ts or str(last_upd) > str(latest_provider_ts)):
                        latest_provider_ts = last_upd
                    logo_url = str(c.get("image") or COINS_BY_ID.get(cid, {}).get("logo", ""))
                    coins.append(
                        {
                            "id": cid,
                            "symbol": str(c.get("symbol", "")).upper(),
                            "name": str(c.get("name", "")),
                            "image": logo_url,
                            "market_cap_rank": c.get("market_cap_rank"),
                            "current_price": float(c.get("current_price") or 0),
                            "price_change_percentage_1h": (
                                float(c["price_change_percentage_1h_in_currency"])
                                if c.get("price_change_percentage_1h_in_currency") is not None
                                else None
                            ),
                            "price_change_percentage_24h": float(
                                c.get("price_change_percentage_24h_in_currency")
                                if c.get("price_change_percentage_24h_in_currency") is not None
                                else (c.get("price_change_percentage_24h") or 0)
                            ),
                            "price_change_percentage_7d": (
                                float(c["price_change_percentage_7d_in_currency"])
                                if c.get("price_change_percentage_7d_in_currency") is not None
                                else None
                            ),
                            "market_cap": (
                                float(c["market_cap"])
                                if c.get("market_cap") is not None
                                else None
                            ),
                            "total_volume": float(c.get("total_volume") or 0),
                            "sparkline_7d": [float(p) for p in spark if p is not None],
                            "last_updated": last_upd,
                        }
                    )
                if coins:
                    return {
                        "coins": coins,
                        "by_id": {c["id"]: c for c in coins},
                        "source": "CoinGecko API (Periodic Live)",
                        "updated_at": fetched_at,
                        "provider_updated_at": _format_api_timestamp(latest_provider_ts),
                        "fetched_epoch": now_epoch,
                        "is_stale": False,
                    }
    except requests.RequestException:
        pass

    coins, source = _fetch_coinbase_overview_live(unique_ids)
    return {
        "coins": coins,
        "by_id": {c["id"]: c for c in coins},
        "source": source,
        "updated_at": fetched_at,
        "provider_updated_at": fetched_at,
        "fetched_epoch": now_epoch,
        "is_stale": False,
    }


def fetch_market_overview(extra_ids: tuple[str, ...] = ()) -> dict[str, Any]:
    """Fetch POPULAR_COINS plus any extra Wishlist / selected coin IDs in one batch."""
    all_ids = tuple(dict.fromkeys([c["id"] for c in POPULAR_COINS] + list(extra_ids)))
    return fetch_batch_market_data(all_ids)


@st.cache_data(ttl=300, show_spinner=False)
def fetch_trending_coin_ids() -> list[str]:
    """Fetch trending coin IDs from CoinGecko (only called when Trending tab is opened)."""
    try:
        resp = _HTTP.get(
            f"{COINGECKO_BASE}/search/trending",
            headers=_coingecko_headers(),
            timeout=API_TIMEOUT_SECONDS,
        )
        if resp.status_code == 200:
            payload = resp.json()
            ids = [
                str(entry.get("item", {}).get("id", ""))
                for entry in payload.get("coins", [])
            ]
            return [cid for cid in ids if cid]
    except requests.RequestException:
        pass
    return []


@st.cache_data(ttl=SEARCH_CACHE_TTL_SECONDS, show_spinner=False)
def search_cryptocurrencies(query: str, limit: int = 6) -> list[dict[str, Any]]:
    """Search cryptocurrencies by name/symbol (local popular matches first, CoinGecko /search fallback)."""
    q = (query or "").strip().lower()
    if not q:
        return []

    local_matches = [
        {
            "id": c["id"],
            "name": c["name"],
            "symbol": c["symbol"],
            "thumb": c.get("logo", ""),
            "market_cap_rank": idx,
        }
        for idx, c in enumerate(POPULAR_COINS, start=1)
        if q in c["name"].lower() or q in c["symbol"].lower() or q in c["id"].lower()
    ]
    if len(local_matches) >= limit or len(q) < 2:
        return local_matches[:limit]

    try:
        resp = _HTTP.get(
            f"{COINGECKO_BASE}/search",
            params={"query": q},
            headers=_coingecko_headers(),
            timeout=API_TIMEOUT_SECONDS,
        )
        if resp.status_code == 200:
            payload = resp.json()
            seen = {m["id"] for m in local_matches}
            for item in payload.get("coins", []):
                cid = str(item.get("id", ""))
                if not cid or cid in seen:
                    continue
                seen.add(cid)
                local_matches.append(
                    {
                        "id": cid,
                        "name": str(item.get("name", cid)),
                        "symbol": str(item.get("symbol", "")).upper(),
                        "thumb": str(item.get("large") or item.get("thumb") or ""),
                        "market_cap_rank": item.get("market_cap_rank"),
                    }
                )
                if len(local_matches) >= limit:
                    break
    except requests.RequestException:
        pass

    return local_matches[:limit]


def compute_freshness_status(payload: dict[str, Any]) -> dict[str, Any]:
    """Return honest freshness status ('Live Market' vs 'Stale Data')."""
    age_s = max(0.0, time.time() - float(payload.get("fetched_epoch") or time.time()))
    is_stale = bool(payload.get("is_stale")) or age_s > FRESHNESS_THRESHOLD_SECONDS
    return {
        "is_stale": is_stale,
        "age_seconds": int(age_s),
        "label": "Stale Data (Cached)" if is_stale else "Live Market (API Periodic)",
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
        repo = get_repository()
        repo.upsert_candles(candles)
    except Exception:
        pass


def _load_db_history_safely(product_id: str, lookback_days: int) -> pd.DataFrame | None:
    if not product_id:
        return None
    try:
        repo = get_repository()
        db_df = repo.get_coin_history(product_id, limit_days=lookback_days)
        if len(db_df) >= 2:
            return pd.DataFrame(
                {
                    "trade_date": db_df["trade_date"],
                    "close_usd": db_df["close_usd"].astype(float),
                    "volume_usd": (db_df["volume_units"] * db_df["close_usd"]).astype(float),
                }
            )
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
    """Fetch cached daily historical price (USD) and trading volume (USD) for any CoinGecko coin."""
    days_clamped = max(HISTORY_LOOKBACK_DAYS, min(int(lookback_days), MAX_CUSTOM_LOOKBACK_DAYS))
    coin_meta = COINS_BY_ID.get(coin_id)
    coinbase_pid = coin_meta.get("coinbase_product_id", "") if coin_meta else ""
    display_name = f"{coin_meta['name']} ({coin_meta['symbol']})" if coin_meta else coin_id
    now_epoch = time.time()
    fetched_at = datetime.fromtimestamp(now_epoch, tz=timezone.utc).strftime(
        "%b %d, %Y · %H:%M:%S UTC"
    )

    # 1. Primary live API: CoinGecko
    try:
        resp = _HTTP.get(
            f"{COINGECKO_BASE}/coins/{coin_id}/market_chart",
            params={
                "vs_currency": "usd",
                "days": days_clamped,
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
                "source": "CoinGecko API (Historical Daily)",
                "updated_at": fetched_at,
                "fetched_epoch": now_epoch,
                "is_stale": False,
            }
    except (requests.RequestException, ValueError, MarketAPIError):
        pass

    # 2. Secondary live API: Coinbase Exchange
    if coinbase_pid and coin_meta:
        try:
            candles = fetch_coinbase_daily_candles(
                product_id=coinbase_pid,
                coin_symbol=coin_meta["symbol"],
                lookback_days=days_clamped,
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
                "source": f"Coinbase Exchange ({coinbase_pid})",
                "updated_at": fetched_at,
                "fetched_epoch": now_epoch,
                "is_stale": False,
            }
        except CoinbaseAPIError:
            pass

    # 3. Database backup if live APIs are unreachable
    db_df = _load_db_history_safely(coinbase_pid, days_clamped)
    if db_df is not None:
        return {
            "df": db_df,
            "source": "Stored Database Backup (Stale)",
            "updated_at": fetched_at,
            "fetched_epoch": now_epoch,
            "is_stale": True,
        }

    raise MarketAPIError(
        f"Unable to load historical market data for {display_name} right now. Please try again shortly."
    )
