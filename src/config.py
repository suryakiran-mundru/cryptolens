"""Configuration constants for CryptoLens."""

APP_NAME = "CryptoLens"
APP_TAGLINE = "Understand, Track and Analyze Your Cryptocurrency Investments."

# Existing Coinbase Exchange daily OHLCV pairs (preserved for Coinbase module & comparison)
COINS = {
    "BTC": {
        "symbol": "BTC",
        "name": "Bitcoin",
        "product_id": "BTC-USD",
        "color": "#f59e0b",
    },
    "ETH": {
        "symbol": "ETH",
        "name": "Ethereum",
        "product_id": "ETH-USD",
        "color": "#4f46e5",
    },
    "SOL": {
        "symbol": "SOL",
        "name": "Solana",
        "product_id": "SOL-USD",
        "color": "#06b6d4",
    },
}

PERIOD_OPTIONS = [7, 30, 90]
DEFAULT_PERIOD = 30
FETCH_LOOKBACK_DAYS = 110  # Covers 90-day view + 7-day moving average warm-up
STALE_DATA_HOURS = 6
DATA_SOURCE_NAME = "Coinbase Exchange"

# Market Explorer & Category Filters (CoinGecko category IDs)
CATEGORIES = {
    "All Categories": None,
    "AI cryptocurrencies": "artificial-intelligence",
    "Meme coins": "meme-token",
    "Stablecoins": "stablecoins",
    "DeFi": "decentralized-finance-defi",
    "Gaming tokens": "gaming",
    "Layer 1": "layer-1",
    "Layer 2": "layer-2",
    "Web3 tokens": "web3",
}

CHART_RANGES = {
    "1H": {"label": "1 Hour", "days": 1, "slice_hours": 1, "ohlc_days": 1},
    "24H": {"label": "24 Hours", "days": 1, "slice_hours": 24, "ohlc_days": 1},
    "7D": {"label": "7 Days", "days": 7, "slice_hours": None, "ohlc_days": 7},
    "30D": {"label": "30 Days", "days": 30, "slice_hours": None, "ohlc_days": 30},
    "90D": {"label": "90 Days", "days": 90, "slice_hours": None, "ohlc_days": 90},
    "1Y": {"label": "1 Year", "days": 365, "slice_hours": None, "ohlc_days": 365},
    "ALL": {"label": "All Time", "days": "max", "slice_hours": None, "ohlc_days": 365},
}
