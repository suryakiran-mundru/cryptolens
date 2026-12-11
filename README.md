# CryptoLens (Streamlit + Render PostgreSQL)

> **“Understand cryptocurrency market behavior.”**

CryptoLens is a mobile-friendly Streamlit dashboard that collects historical daily prices and trading volumes for **Bitcoin (`BTC-USD`)**, **Ethereum (`ETH-USD`)**, and **Solana (`SOL-USD`)** from **Coinbase Exchange**, stores them in **Render PostgreSQL** (with automatic local SQLite fallback for local development), and presents interactive charts and side-by-side comparisons.

> **Market Observation Only:** CryptoLens is built for observing historical cryptocurrency market behavior, not financial or investment advice.

## Features

- **Coins & Time Windows:** Select `BTC`, `ETH`, or `SOL` over **7-day**, **30-day**, or **90-day** periods.
- **Key Metrics & Charts:**
  - Closing price in USD + **7-day moving average** overlaid on the price chart.
  - Period percentage change (`7D`, `30D`, `90D`).
  - Daily trading volume labeled explicitly in **units of the selected coin** (`BTC`, `ETH`, or `SOL`) with a dashed period-average line.
- **Individual Date Inspector:** Pick any date in the selected window to inspect exact Open, High, Low, Close (USD), 7-Day Moving Average, daily move, and trading volume—plus a full historical data table.
- **Side-by-Side Comparison:** Compare two coins over the same period, normalized to `0.00%` on the exact same starting date alongside a comparative metrics table.
- **Freshness & Source Transparency:** Displays `Coinbase Exchange`, the latest candle date, last UTC sync timestamp, and active database backend (`Render PostgreSQL` or `Local SQLite`).

## Local Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

By default, if `DATABASE_URL` is not set, CryptoLens uses a local SQLite database at `data/cryptolens.db` so you can develop and test immediately.

Run unit tests:

```bash
python -m unittest discover -s tests
```

## Deploying with Render PostgreSQL + Streamlit

You have two easy ways to make CryptoLens accessible via a public link:

### Option A: Render PostgreSQL + Streamlit Community Cloud (Recommended Free Setup)

1. Push this repository (`cryptolens-streamlit`) to GitHub.
2. **Create the Database on Render:**
   - Go to [Render Dashboard](https://dashboard.render.com/) -> **New +** -> **PostgreSQL** (Free plan).
   - After creation, copy the **External Database URL** (starts with `postgresql://...`).
3. **Deploy the App on Streamlit Community Cloud:**
   - Go to [share.streamlit.io](https://share.streamlit.io/) -> **New app** -> select your GitHub repo and `app.py`.
   - Open **Advanced settings -> Secrets** and add:
     ```toml
     DATABASE_URL = "postgresql://USER:PASSWORD@HOST.oregon-postgres.render.com/DBNAME?sslmode=require"
     ```
   - Click **Deploy**.

### Option B: Deploy Both Database & Streamlit App on Render (`render.yaml`)

1. Push this repository to GitHub.
2. In Render Dashboard, choose **New + -> Blueprint** and select your repo.
3. Render reads `render.yaml` and automatically provisions both `cryptolens-db` (PostgreSQL) and `cryptolens-streamlit` (Web Service) with `DATABASE_URL` wired automatically.
