"""Market-wide CoinGecko API client + CryptoCompare news with caching and resilient fallbacks."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd
import requests

from src.config import CHART_RANGES
from src.database import resolve_secret

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
CRYPTOCOMPARE_NEWS_URL = "https://min-api.cryptocompare.com/data/v2/news/?lang=EN"
REQUEST_TIMEOUT = 10

_MEM_CACHE: dict[str, tuple[float, Any]] = {}


def _cache_get(key: str, ttl_seconds: int) -> Any | None:
    entry = _MEM_CACHE.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.time() - ts > ttl_seconds:
        return None
    return value


def _cache_set(key: str, value: Any) -> Any:
    _MEM_CACHE[key] = (time.time(), value)
    return value


def _cg_headers() -> dict[str, str]:
    headers = {"Accept": "application/json", "User-Agent": "CryptoLens/2.0"}
    api_key = resolve_secret("COINGECKO_API_KEY")
    if api_key:
        headers["x-cg-demo-api-key"] = api_key
    return headers


def _get_json(url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> Any:
    resp = requests.get(url, params=params, headers=headers or _cg_headers(), timeout=REQUEST_TIMEOUT)
    if resp.status_code == 429:
        raise RuntimeError("Market API rate limit reached (HTTP 429).")
    if resp.status_code != 200:
        raise RuntimeError(f"Market API returned HTTP {resp.status_code}.")
    return resp.json()


# Curated resilient fallback so UI stays usable if CoinGecko rate-limits or offline
_FALLBACK_COINS = [
    {"id": "bitcoin", "market_cap_rank": 1, "symbol": "btc", "name": "Bitcoin", "image": "https://assets.coingecko.com/coins/images/1/small/bitcoin.png", "current_price": 89420.0, "price_change_percentage_1h_in_currency": 0.42, "price_change_percentage_24h_in_currency": 2.18, "price_change_percentage_7d_in_currency": 5.64, "market_cap": 1768000000000, "total_volume": 38400000000, "circulating_supply": 19780000, "total_supply": 21000000, "max_supply": 21000000, "high_24h": 90150.0, "low_24h": 87200.0, "ath": 108000.0, "atl": 67.81, "categories": ["Layer 1"]},
    {"id": "ethereum", "market_cap_rank": 2, "symbol": "eth", "name": "Ethereum", "image": "https://assets.coingecko.com/coins/images/279/small/ethereum.png", "current_price": 3240.0, "price_change_percentage_1h_in_currency": -0.15, "price_change_percentage_24h_in_currency": 1.84, "price_change_percentage_7d_in_currency": 4.12, "market_cap": 390000000000, "total_volume": 19200000000, "circulating_supply": 120400000, "total_supply": 120400000, "max_supply": None, "high_24h": 3290.0, "low_24h": 3150.0, "ath": 4878.0, "atl": 0.43, "categories": ["Layer 1"]},
    {"id": "tether", "market_cap_rank": 3, "symbol": "usdt", "name": "Tether", "image": "https://assets.coingecko.com/coins/images/325/small/Tether.png", "current_price": 1.0, "price_change_percentage_1h_in_currency": 0.01, "price_change_percentage_24h_in_currency": 0.02, "price_change_percentage_7d_in_currency": 0.03, "market_cap": 138000000000, "total_volume": 64000000000, "circulating_supply": 138000000000, "total_supply": 138000000000, "max_supply": None, "high_24h": 1.001, "low_24h": 0.999, "ath": 1.32, "atl": 0.57, "categories": ["Stablecoins"]},
    {"id": "solana", "market_cap_rank": 4, "symbol": "sol", "name": "Solana", "image": "https://assets.coingecko.com/coins/images/4128/small/solana.png", "current_price": 196.4, "price_change_percentage_1h_in_currency": 0.85, "price_change_percentage_24h_in_currency": 4.56, "price_change_percentage_7d_in_currency": 9.81, "market_cap": 94200000000, "total_volume": 5800000000, "circulating_supply": 479600000, "total_supply": 589000000, "max_supply": None, "high_24h": 201.0, "low_24h": 186.5, "ath": 263.0, "atl": 0.50, "categories": ["Layer 1"]},
    {"id": "dogecoin", "market_cap_rank": 7, "symbol": "doge", "name": "Dogecoin", "image": "https://assets.coingecko.com/coins/images/5/small/dogecoin.png", "current_price": 0.342, "price_change_percentage_1h_in_currency": -0.62, "price_change_percentage_24h_in_currency": -2.35, "price_change_percentage_7d_in_currency": 3.40, "market_cap": 50300000000, "total_volume": 3400000000, "circulating_supply": 147100000000, "total_supply": 147100000000, "max_supply": None, "high_24h": 0.358, "low_24h": 0.331, "ath": 0.731, "atl": 0.000086, "categories": ["Meme coins"]},
    {"id": "chainlink", "market_cap_rank": 12, "symbol": "link", "name": "Chainlink", "image": "https://assets.coingecko.com/coins/images/877/small/chainlink-new-logo.png", "current_price": 22.45, "price_change_percentage_1h_in_currency": 0.55, "price_change_percentage_24h_in_currency": 3.92, "price_change_percentage_7d_in_currency": 11.2, "market_cap": 14100000000, "total_volume": 920000000, "circulating_supply": 626800000, "total_supply": 1000000000, "max_supply": 1000000000, "high_24h": 23.1, "low_24h": 21.4, "ath": 52.7, "atl": 0.148, "categories": ["Web3 tokens", "DeFi"]},
    {"id": "uniswap", "market_cap_rank": 20, "symbol": "uni", "name": "Uniswap", "image": "https://assets.coingecko.com/coins/images/12504/small/uni.jpg", "current_price": 13.8, "price_change_percentage_1h_in_currency": -0.35, "price_change_percentage_24h_in_currency": -1.42, "price_change_percentage_7d_in_currency": 2.15, "market_cap": 8300000000, "total_volume": 410000000, "circulating_supply": 600000000, "total_supply": 1000000000, "max_supply": 1000000000, "high_24h": 14.3, "low_24h": 13.4, "ath": 44.92, "atl": 1.03, "categories": ["DeFi"]},
    {"id": "render-token", "market_cap_rank": 28, "symbol": "render", "name": "Render", "image": "https://assets.coingecko.com/coins/images/11636/small/rndr.png", "current_price": 7.65, "price_change_percentage_1h_in_currency": 1.25, "price_change_percentage_24h_in_currency": 6.84, "price_change_percentage_7d_in_currency": 14.5, "market_cap": 3960000000, "total_volume": 520000000, "circulating_supply": 517000000, "total_supply": 532000000, "max_supply": 644000000, "high_24h": 7.9, "low_24h": 7.1, "ath": 13.53, "atl": 0.036, "categories": ["AI cryptocurrencies", "Web3 tokens"]},
    {"id": "arbitrum", "market_cap_rank": 36, "symbol": "arb", "name": "Arbitrum", "image": "https://assets.coingecko.com/coins/images/16547/small/arb.jpg", "current_price": 0.92, "price_change_percentage_1h_in_currency": 0.18, "price_change_percentage_24h_in_currency": -0.85, "price_change_percentage_7d_in_currency": 1.9, "market_cap": 3760000000, "total_volume": 380000000, "circulating_supply": 4090000000, "total_supply": 10000000000, "max_supply": 10000000000, "high_24h": 0.96, "low_24h": 0.90, "ath": 2.39, "atl": 0.43, "categories": ["Layer 2"]},
    {"id": "immutable-x", "market_cap_rank": 48, "symbol": "imx", "name": "Immutable", "image": "https://assets.coingecko.com/coins/images/17233/small/immutableX-symbol-BLK-RGB.png", "current_price": 1.54, "price_change_percentage_1h_in_currency": -0.44, "price_change_percentage_24h_in_currency": 2.75, "price_change_percentage_7d_in_currency": 8.1, "market_cap": 2590000000, "total_volume": 145000000, "circulating_supply": 1680000000, "total_supply": 2000000000, "max_supply": 2000000000, "high_24h": 1.59, "low_24h": 1.48, "ath": 9.52, "atl": 0.37, "categories": ["Gaming tokens", "Layer 2"]},
]


def _enrich_fallback_coin(c: dict[str, Any]) -> dict[str, Any]:
    price = float(c["current_price"])
    spark = [round(price * (0.94 + 0.01 * i), 6) for i in range(7)]
    spark[-1] = price
    out = dict(c)
    out["sparkline_in_7d"] = {"price": spark}
    return out


def fetch_global_market_stats() -> dict[str, Any]:
    """Fetch global market cap, 24h volume, and BTC/ETH dominance."""
    cached = _cache_get("global", ttl_seconds=180)
    if cached:
        return cached
    try:
        payload = _get_json(f"{COINGECKO_BASE}/global")
        data = payload.get("data", {})
        result = {
            "total_market_cap_usd": float(data.get("total_market_cap", {}).get("usd", 0)),
            "total_volume_24h_usd": float(data.get("total_volume", {}).get("usd", 0)),
            "btc_dominance": float(data.get("market_cap_percentage", {}).get("btc", 0)),
            "eth_dominance": float(data.get("market_cap_percentage", {}).get("eth", 0)),
            "market_cap_change_24h_pct": float(data.get("market_cap_change_percentage_24h_usd", 0)),
            "active_cryptocurrencies": int(data.get("active_cryptocurrencies", 0)),
            "source": "CoinGecko Live",
            "updated_at": datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC"),
        }
        return _cache_set("global", result)
    except Exception:
        return {
            "total_market_cap_usd": 3_120_000_000_000,
            "total_volume_24h_usd": 148_500_000_000,
            "btc_dominance": 56.6,
            "eth_dominance": 12.5,
            "market_cap_change_24h_pct": 1.85,
            "active_cryptocurrencies": 14800,
            "source": "Market Snapshot (API busy)",
            "updated_at": datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC"),
        }


def fetch_market_coins(
    page: int = 1,
    per_page: int = 50,
    category_id: str | None = None,
) -> tuple[list[dict[str, Any]], str, str]:
    """Fetch paginated cryptocurrencies with 1h/24h/7d %, volume, mcap, and 7d sparkline."""
    cache_key = f"markets:{page}:{per_page}:{category_id or 'all'}"
    cached = _cache_get(cache_key, ttl_seconds=120)
    if cached:
        return cached

    params: dict[str, Any] = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": per_page,
        "page": page,
        "sparkline": "true",
        "price_change_percentage": "1h,24h,7d",
    }
    if category_id:
        params["category"] = category_id

    try:
        rows = _get_json(f"{COINGECKO_BASE}/coins/markets", params=params)
        if not isinstance(rows, list) or len(rows) == 0:
            raise RuntimeError("Empty market response")
        ts = datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC")
        return _cache_set(cache_key, (rows, "CoinGecko Live", ts))
    except Exception:
        fallback = [_enrich_fallback_coin(c) for c in _FALLBACK_COINS]
        if category_id:
            cat_label = next(
                (k for k, v in {
                    "AI cryptocurrencies": "artificial-intelligence",
                    "Meme coins": "meme-token",
                    "Stablecoins": "stablecoins",
                    "DeFi": "decentralized-finance-defi",
                    "Gaming tokens": "gaming",
                    "Layer 1": "layer-1",
                    "Layer 2": "layer-2",
                    "Web3 tokens": "web3",
                }.items() if v == category_id),
                None,
            )
            if cat_label:
                filtered = [c for c in fallback if cat_label in c.get("categories", [])]
                if filtered:
                    fallback = filtered
        ts = datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC")
        return (fallback, "Market Snapshot (API busy)", ts)


def fetch_trending_coins() -> list[dict[str, Any]]:
    """Fetch trending coins from CoinGecko."""
    cached = _cache_get("trending", ttl_seconds=300)
    if cached:
        return cached
    try:
        payload = _get_json(f"{COINGECKO_BASE}/search/trending")
        items = []
        for entry in payload.get("coins", [])[:7]:
            item = entry.get("item", {})
            items.append(
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "symbol": str(item.get("symbol", "")).upper(),
                    "market_cap_rank": item.get("market_cap_rank"),
                    "thumb": item.get("small") or item.get("thumb"),
                    "price_btc": item.get("price_btc"),
                }
            )
        return _cache_set("trending", items)
    except Exception:
        return [
            {"id": c["id"], "name": c["name"], "symbol": c["symbol"].upper(), "market_cap_rank": c["market_cap_rank"], "thumb": c["image"]}
            for c in _FALLBACK_COINS[:5]
        ]


def fetch_coin_details(coin_id: str) -> dict[str, Any]:
    """Fetch rich coin metadata (description, homepage, explorer, ATH/ATL, supplies)."""
    cache_key = f"detail:{coin_id}"
    cached = _cache_get(cache_key, ttl_seconds=300)
    if cached:
        return cached

    try:
        d = _get_json(
            f"{COINGECKO_BASE}/coins/{coin_id}",
            params={
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
            },
        )
        m = d.get("market_data", {})
        links = d.get("links", {})
        homepages = [u for u in (links.get("homepage") or []) if u]
        explorers = [u for u in (links.get("blockchain_site") or []) if u]
        desc_raw = (d.get("description") or {}).get("en") or ""
        desc_clean = _strip_html(desc_raw)[:900] or "No project description provided."

        result = {
            "id": d.get("id", coin_id),
            "symbol": str(d.get("symbol", "")).upper(),
            "name": d.get("name", coin_id.title()),
            "image": (d.get("image") or {}).get("large") or (d.get("image") or {}).get("small") or "",
            "market_cap_rank": d.get("market_cap_rank"),
            "current_price": float((m.get("current_price") or {}).get("usd") or 0),
            "change_1h": float((m.get("price_change_percentage_1h_in_currency") or {}).get("usd") or 0),
            "change_24h": float(m.get("price_change_percentage_24h") or 0),
            "change_7d": float(m.get("price_change_percentage_7d") or 0),
            "high_24h": float((m.get("high_24h") or {}).get("usd") or 0),
            "low_24h": float((m.get("low_24h") or {}).get("usd") or 0),
            "ath": float((m.get("ath") or {}).get("usd") or 0),
            "atl": float((m.get("atl") or {}).get("usd") or 0),
            "market_cap": float((m.get("market_cap") or {}).get("usd") or 0),
            "total_volume": float((m.get("total_volume") or {}).get("usd") or 0),
            "circulating_supply": m.get("circulating_supply"),
            "total_supply": m.get("total_supply"),
            "max_supply": m.get("max_supply"),
            "description": desc_clean,
            "homepage": homepages[0] if homepages else "",
            "explorers": explorers[:3],
            "genesis_date": d.get("genesis_date") or "N/A",
            "hashing_algorithm": d.get("hashing_algorithm") or "N/A",
            "categories": d.get("categories") or [],
            "source": "CoinGecko Live",
        }
        return _cache_set(cache_key, result)
    except Exception:
        match = next((c for c in _FALLBACK_COINS if c["id"] == coin_id), _FALLBACK_COINS[0])
        return {
            "id": match["id"],
            "symbol": match["symbol"].upper(),
            "name": match["name"],
            "image": match["image"],
            "market_cap_rank": match["market_cap_rank"],
            "current_price": match["current_price"],
            "change_1h": match["price_change_percentage_1h_in_currency"],
            "change_24h": match["price_change_percentage_24h_in_currency"],
            "change_7d": match["price_change_percentage_7d_in_currency"],
            "high_24h": match["high_24h"],
            "low_24h": match["low_24h"],
            "ath": match["ath"],
            "atl": match["atl"],
            "market_cap": match["market_cap"],
            "total_volume": match["total_volume"],
            "circulating_supply": match["circulating_supply"],
            "total_supply": match["total_supply"],
            "max_supply": match["max_supply"],
            "description": f"{match['name']} ({match['symbol'].upper()}) market snapshot (live details temporarily unavailable).",
            "homepage": "",
            "explorers": [],
            "genesis_date": "N/A",
            "hashing_algorithm": "N/A",
            "categories": match.get("categories", []),
            "source": "Market Snapshot (API busy)",
        }


def fetch_coin_chart_and_ohlc(
    coin_id: str, range_key: str = "30D"
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Fetch price history DataFrame and OHLC candlestick DataFrame for a coin & time range."""
    cfg = CHART_RANGES.get(range_key, CHART_RANGES["30D"])
    cache_key = f"chart:{coin_id}:{range_key}"
    cached = _cache_get(cache_key, ttl_seconds=180)
    if cached:
        return cached

    days = cfg["days"]
    ohlc_days = cfg["ohlc_days"]
    slice_hours = cfg["slice_hours"]

    price_df = pd.DataFrame()
    ohlc_df = pd.DataFrame()
    source = "CoinGecko Live"

    try:
        chart_data = _get_json(
            f"{COINGECKO_BASE}/coins/{coin_id}/market_chart",
            params={"vs_currency": "usd", "days": days},
        )
        prices = chart_data.get("prices", [])
        vols = chart_data.get("total_volumes", [])
        vol_map = {int(ts): float(v) for ts, v in vols}
        rows = [
            {
                "timestamp": datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc),
                "price_usd": float(p),
                "volume_usd": vol_map.get(int(ts), 0.0),
            }
            for ts, p in prices
        ]
        price_df = pd.DataFrame(rows)
        if slice_hours and not price_df.empty:
            cutoff = price_df["timestamp"].max() - timedelta(hours=slice_hours)
            sliced = price_df[price_df["timestamp"] >= cutoff]
            if len(sliced) >= 2:
                price_df = sliced.reset_index(drop=True)
    except Exception:
        source = "Market Snapshot (API busy)"

    try:
        ohlc_raw = _get_json(
            f"{COINGECKO_BASE}/coins/{coin_id}/ohlc",
            params={"vs_currency": "usd", "days": ohlc_days},
        )
        if isinstance(ohlc_raw, list) and len(ohlc_raw) > 0:
            ohlc_df = pd.DataFrame(
                [
                    {
                        "timestamp": datetime.fromtimestamp(r[0] / 1000.0, tz=timezone.utc),
                        "open": float(r[1]),
                        "high": float(r[2]),
                        "low": float(r[3]),
                        "close": float(r[4]),
                    }
                    for r in ohlc_raw
                    if len(r) >= 5
                ]
            )
    except Exception:
        pass

    if price_df.empty:
        match = next((c for c in _FALLBACK_COINS if c["id"] == coin_id), _FALLBACK_COINS[0])
        base_p = float(match["current_price"])
        now = datetime.now(timezone.utc)
        n = 24 if slice_hours else (int(days) if isinstance(days, int) else 90)
        pts = []
        for i in range(n):
            dt = now - timedelta(hours=(n - i)) if slice_hours else now - timedelta(days=(n - i))
            factor = 0.92 + 0.08 * (i / max(n - 1, 1))
            pts.append({"timestamp": dt, "price_usd": round(base_p * factor, 6), "volume_usd": match["total_volume"]})
        price_df = pd.DataFrame(pts)
        source = "Market Snapshot (API busy)"

    return _cache_set(cache_key, (price_df, ohlc_df, source))


def fetch_crypto_news(coin_symbol: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Fetch recent cryptocurrency news from CryptoCompare public feed with fallback."""
    cache_key = f"news:{coin_symbol or 'all'}"
    cached = _cache_get(cache_key, ttl_seconds=300)
    if cached:
        return cached

    try:
        params: dict[str, Any] = {"lang": "EN"}
        if coin_symbol:
            params["categories"] = coin_symbol.upper()
        payload = _get_json("https://min-api.cryptocompare.com/data/v2/news/", params=params, headers={"Accept": "application/json"})
        articles = []
        for item in (payload.get("Data") or [])[:limit]:
            pub_ts = int(item.get("published_on") or 0)
            articles.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "source": item.get("source_info", {}).get("name") or item.get("source", "Crypto News"),
                    "published_at": datetime.fromtimestamp(pub_ts, tz=timezone.utc).strftime("%b %d, %H:%M UTC") if pub_ts else "",
                    "body": str(item.get("body", ""))[:180],
                }
            )
        if articles:
            return _cache_set(cache_key, articles)
    except Exception:
        pass

    return [
        {
            "title": "Crypto Market Observation: Track Bitcoin, Ethereum & Altcoin Cycles with CryptoLens",
            "url": "https://www.coingecko.com/",
            "source": "CryptoLens Feed",
            "published_at": datetime.now(timezone.utc).strftime("%b %d, %H:%M UTC"),
            "body": "Live external news feed temporarily unreachable; explore real-time prices, volatility, and portfolios across markets.",
        }
    ]


def _strip_html(raw: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", text).strip()
