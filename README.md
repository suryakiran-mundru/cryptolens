# CryptoLens

> **Understand Cryptocurrency Market Behavior.**

CryptoLens is a fast, beginner-friendly, dark-fintech cryptocurrency analytics dashboard built with **Python**, **Streamlit**, **Pandas**, **NumPy**, and **Plotly**.

## Core Sections

1. **Market Overview** — *What is happening in the cryptocurrency market?*
   Live prices, 24h percentage changes, market capitalization, 24h trading volume, search, and sorting for popular coins (`BTC`, `ETH`, `SOL`, `BNB`, `XRP`, `DOGE`, `ADA`, `AVAX`, `LINK`, `DOT`).
2. **Price Analysis** — *How has the cryptocurrency price changed?*
   7-day and 30-day historical price charts with starting price, current price, highest/lowest price, and automatic percentage change calculations.
3. **Volatility Analysis** — *How much has the cryptocurrency price fluctuated?*
   Daily returns, historical volatility (standard deviation of daily returns), daily return bar chart, price fluctuation chart, and plain-English interpretation.
4. **Volume Analysis** — *How active is cryptocurrency trading?*
   Daily trading volume chart, period average, comparison with the previous 7-day average, and `Volume Ratio = Current Volume / Average Volume`.
5. **Coin Comparison** — *Which of the two cryptocurrencies performed better during the selected period?*
   Compares two coins normalized to **0.00%** on the exact same starting date so relative performance is clear across any price scale.

## Performance & Architecture

- Uses `@st.cache_data` (`120s` for market overview, `300s` for coin history) to eliminate duplicate API calls across reruns and section switches.
- Loads only the curated coin data needed by the active section with strict HTTP timeouts (`8s`), automatic CoinGecko -> Coinbase Exchange live fallback, and optional PostgreSQL/SQLite historical backup (`src/database.py`).

## Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Deploy on Streamlit Community Cloud

Push to GitHub and deploy `app.py` on [share.streamlit.io](https://share.streamlit.io/). Optionally set `DATABASE_URL` (Render PostgreSQL) or `COINGECKO_API_KEY` in **Secrets**.
