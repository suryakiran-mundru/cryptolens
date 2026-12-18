"""Central configuration for CryptoLens."""

from __future__ import annotations

APP_NAME = "CryptoLens"
APP_TAGLINE = "Understand Cryptocurrency Market Behavior."

# Curated popular cryptocurrencies (single batch API request; no market-wide bloat)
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
        "id": "tether",
        "symbol": "USDT",
        "name": "Tether",
        "coinbase_product_id": "USDT-USD",
        "color": "#10B981",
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

# Legacy alias preserved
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

# Supported display currencies (USD & INR prioritized first, followed by all requested currencies)
SUPPORTED_CURRENCIES: dict[str, tuple[str, str]] = {
    "USD": ("US Dollar", "$"),
    "INR": ("Indian Rupee", "₹"),
    "EUR": ("Euro", "€"),
    "GBP": ("British Pound", "£"),
    "JPY": ("Japanese Yen", "¥"),
    "CNY": ("Chinese Yuan", "¥"),
    "CAD": ("Canadian Dollar", "CA$"),
    "AUD": ("Australian Dollar", "A$"),
    "CHF": ("Swiss Franc", "CHF "),
    "SGD": ("Singapore Dollar", "S$"),
    "AED": ("UAE Dirham", "AED "),
    "SAR": ("Saudi Riyal", "SAR "),
    "KRW": ("South Korean Won", "₩"),
    "RUB": ("Russian Ruble", "₽"),
    "BRL": ("Brazilian Real", "R$"),
    "MXN": ("Mexican Peso", "MX$"),
    "ZAR": ("South African Rand", "R "),
    "NZD": ("New Zealand Dollar", "NZ$"),
    "PKR": ("Pakistani Rupee", "₨"),
    "BDT": ("Bangladeshi Taka", "৳"),
    "LKR": ("Sri Lankan Rupee", "Rs "),
    "NPR": ("Nepalese Rupee", "रू "),
    "IDR": ("Indonesian Rupiah", "Rp "),
    "MYR": ("Malaysian Ringgit", "RM "),
    "THB": ("Thai Baht", "฿"),
    "TRY": ("Turkish Lira", "₺"),
    "VND": ("Vietnamese Dong", "₫"),
    "PHP": ("Philippine Peso", "₱"),
    "AFN": ("Afghan Afghani", "؋"),
    "QAR": ("Qatari Riyal", "QAR "),
    "KWD": ("Kuwaiti Dinar", "KWD "),
    "BHD": ("Bahraini Dinar", "BHD "),
    "OMR": ("Omani Rial", "OMR "),
    "ILS": ("Israeli New Shekel", "₪"),
    "ARS": ("Argentine Peso", "ARS "),
    "ALL": ("Albanian Lek", "ALL "),
    "DZD": ("Algerian Dinar", "DZD "),
    "AOA": ("Angolan Kwanza", "Kz "),
    "AMD": ("Armenian Dram", "֏"),
    "AZN": ("Azerbaijani Manat", "₼"),
    "BSD": ("Bahamian Dollar", "B$"),
    "BBD": ("Barbadian Dollar", "Bds$"),
    "BYN": ("Belarusian Ruble", "Br "),
    "BTN": ("Bhutanese Ngultrum", "Nu. "),
    "BOB": ("Bolivian Boliviano", "Bs "),
    "BWP": ("Botswana Pula", "P "),
    "KHR": ("Cambodian Riel", "៛"),
    "CLP": ("Chilean Peso", "CLP "),
    "COP": ("Colombian Peso", "COP "),
    "CRC": ("Costa Rican Colón", "₡"),
    "CZK": ("Czech Koruna", "Kč "),
    "DKK": ("Danish Krone", "kr "),
    "EGP": ("Egyptian Pound", "E£"),
    "ETB": ("Ethiopian Birr", "Br "),
    "GHS": ("Ghanaian Cedi", "₵"),
    "HKD": ("Hong Kong Dollar", "HK$"),
    "HUF": ("Hungarian Forint", "Ft "),
    "ISK": ("Icelandic Króna", "ISK "),
    "IRR": ("Iranian Rial", "IRR "),
    "IQD": ("Iraqi Dinar", "IQD "),
    "JMD": ("Jamaican Dollar", "J$"),
    "JOD": ("Jordanian Dinar", "JOD "),
    "KZT": ("Kazakhstani Tenge", "₸"),
    "KES": ("Kenyan Shilling", "KSh "),
    "LBP": ("Lebanese Pound", "LBP "),
    "LYD": ("Libyan Dinar", "LYD "),
    "MVR": ("Maldivian Rufiyaa", "Rf "),
    "MUR": ("Mauritian Rupee", "Rs "),
    "MAD": ("Moroccan Dirham", "MAD "),
    "MMK": ("Myanmar Kyat", "K "),
    "NGN": ("Nigerian Naira", "₦"),
    "NOK": ("Norwegian Krone", "kr "),
    "PYG": ("Paraguayan Guarani", "₲"),
    "PEN": ("Peruvian Sol", "S/ "),
    "PLN": ("Polish Złoty", "zł "),
    "RON": ("Romanian Leu", "lei "),
    "RSD": ("Serbian Dinar", "RSD "),
    "SEK": ("Swedish Krona", "kr "),
    "TZS": ("Tanzanian Shilling", "TSh "),
    "TND": ("Tunisian Dinar", "TND "),
    "UAH": ("Ukrainian Hryvnia", "₴"),
    "UYU": ("Uruguayan Peso", "$U "),
    "VES": ("Venezuelan Bolívar", "Bs.S "),
    "ZMW": ("Zambian Kwacha", "ZK "),
    "ZWG": ("Zimbabwe Gold", "ZiG "),
}

PERIOD_OPTIONS = [7, 30]
DEFAULT_PERIOD = 30
HISTORY_LOOKBACK_DAYS = 38  # 30-day window + 7-day baseline for previous 7-day volume average
FETCH_LOOKBACK_DAYS = HISTORY_LOOKBACK_DAYS

MARKET_CACHE_TTL_SECONDS = 45
HISTORY_CACHE_TTL_SECONDS = 300
FX_CACHE_TTL_SECONDS = 1800
AUTO_REFRESH_SECONDS = 60
FRESHNESS_THRESHOLD_SECONDS = 180
API_TIMEOUT_SECONDS = 8

NAV_SECTIONS = [
    "Market Overview",
    "Price Analysis",
    "Volatility Analysis",
    "Volume Analysis",
    "Coin Comparison",
]
