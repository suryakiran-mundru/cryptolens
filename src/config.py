"""Configuration constants for CryptoLens."""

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
