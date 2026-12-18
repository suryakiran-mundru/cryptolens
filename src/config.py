"""Central configuration for CryptoLens."""

from __future__ import annotations

APP_NAME = "CryptoLens"
APP_TAGLINE = "Understand Cryptocurrency Market Behavior."

# Curated popular cryptocurrencies (fast targeted API queries; no unnecessary market-wide loads)
POPULAR_COINS: list[dict[str, str]] = [
    {
        "id": "bitcoin",
        "symbol": "BTC",
        "name": "Bitcoin",
        "coinbase_product_id": "BTC-USD",
        "color": "#38BDF8",
    },
    {
        "id": "ethereum",
        "symbol": "ETH",
        "name": "Ethereum",
        "coinbase_product_id": "ETH-USD",
        "color": "#60A5FA",
    },
    {
        "id": "solana",
        "symbol": "SOL",
        "name": "Solana",
        "coinbase_product_id": "SOL-USD",
        "color": "#22D3EE",
    },
    {
        "id": "binancecoin",
        "symbol": "BNB",
        "name": "BNB",
        "coinbase_product_id": "",
        "color": "#F59E0B",
    },
    {
        "id": "ripple",
        "symbol": "XRP",
        "name": "XRP",
        "coinbase_product_id": "XRP-USD",
        "color": "#818CF8",
    },
    {
        "id": "dogecoin",
        "symbol": "DOGE",
        "name": "Dogecoin",
        "coinbase_product_id": "DOGE-USD",
        "color": "#FBBF24",
    },
    {
        "id": "cardano",
        "symbol": "ADA",
        "name": "Cardano",
        "coinbase_product_id": "ADA-USD",
        "color": "#3B82F6",
    },
    {
        "id": "avalanche-2",
        "symbol": "AVAX",
        "name": "Avalanche",
        "coinbase_product_id": "AVAX-USD",
        "color": "#F43F5E",
    },
    {
        "id": "chainlink",
        "symbol": "LINK",
        "name": "Chainlink",
        "coinbase_product_id": "LINK-USD",
        "color": "#0EA5E9",
    },
    {
        "id": "polkadot",
        "symbol": "DOT",
        "name": "Polkadot",
        "coinbase_product_id": "DOT-USD",
        "color": "#EC4899",
    },
]

COINS_BY_ID: dict[str, dict[str, str]] = {c["id"]: c for c in POPULAR_COINS}
COINS_BY_SYMBOL: dict[str, dict[str, str]] = {c["symbol"]: c for c in POPULAR_COINS}

# Legacy alias preserved for any callers referencing COINS
COINS = {
    sym: {
        "symbol": c["symbol"],
        "name": c["name"],
        "product_id": c["coinbase_product_id"],
        "color": c["color"],
    }
    for sym, c in COINS_BY_SYMBOL.items()
    if c["coinbase_product_id"]
}

PERIOD_OPTIONS = [7, 30]
DEFAULT_PERIOD = 30
HISTORY_LOOKBACK_DAYS = 38  # 30-day window + 7-day baseline for previous 7-day volume average
FETCH_LOOKBACK_DAYS = HISTORY_LOOKBACK_DAYS

MARKET_CACHE_TTL_SECONDS = 120
HISTORY_CACHE_TTL_SECONDS = 300
API_TIMEOUT_SECONDS = 8

NAV_SECTIONS = [
    "Market Overview",
    "Price Analysis",
    "Volatility Analysis",
    "Volume Analysis",
    "Coin Comparison",
]
