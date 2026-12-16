# CryptoLens — Cryptocurrency Analytics & Portfolio Management Platform

> **“Understand, Track and Analyze Your Cryptocurrency Investments.”**

CryptoLens is a responsive, mobile-friendly Streamlit + Render PostgreSQL web application combining live market exploration, Coinbase Exchange historical analysis, multi-portfolio management, watchlists, price alerts, investment reports (CSV/PDF), and role-based user authentication.

> **Market Observation & Portfolio Tracker:** CryptoLens is built for observing market behavior and tracking personal holdings — not financial or investment advice.

## Key Features

- **Authentication & Security (`src/auth.py`):**
  - Registration & login with `bcrypt` password hashing and strength validation
  - Email verification codes & password reset (SMTP when configured, with in-app verification fallback)
  - Optional **Google OAuth2** (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`)
  - **Two-Factor Authentication (TOTP 2FA)** with QR code setup (`pyotp` + `qrcode`)
  - **Remember Me** persistent sessions, **Guest Mode**, and **User / Admin RBAC**
- **Home Dashboard (`src/views/home_view.py`):**
  - Portfolio value, invested amount, total P&L, daily P&L, overall return %, and asset count
  - Global market cap, 24h volume, BTC/ETH dominance, top gainers/losers, trending, recently viewed, portfolio performance graph, market overview chart, and crypto news
- **Market Explorer & Coin Details (`src/views/market_view.py`, `src/views/coin_detail_view.py`):**
  - Search with live suggestions, category filters (`AI`, `Meme`, `Stablecoins`, `DeFi`, `Gaming`, `Layer 1`, `Layer 2`, `Web3`), price/market-cap/volume filters, `1h`/`24h`/`7d` metrics, 7-day sparklines, and pagination
  - Dedicated coin details with `1H`/`24H`/`7D`/`30D`/`90D`/`1Y`/`ALL` price line & OHLC candlestick charts, ATH/ATL, supply stats, project links, news, and quick actions
- **Coinbase Exchange Comparison (`src/views/coinbase_compare_view.py`):**
  - Stores daily `BTC-USD`, `ETH-USD`, and `SOL-USD` candles from Coinbase Exchange in PostgreSQL/SQLite with `7D`/`30D`/`90D` windows, 7-day moving average, coin-unit volume, date inspector, and normalized two-coin comparison
- **Portfolios, Watchlist, Alerts & Reports (`src/views/portfolio_view.py`, `src/portfolio.py`):**
  - Multiple portfolios per user, live P&L & allocation charts, watchlist stars, price alerts, and **CSV / PDF** investment report downloads
- **Admin Panel (`src/views/account_view.py`):**
  - System/database metrics, user role & verification management, and manual Coinbase sync

## Local Development

```bash
cd cryptolens-streamlit
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Deploying to Streamlit Community Cloud + Render PostgreSQL

1. Create a free PostgreSQL database on [Render](https://dashboard.render.com/) and copy the **External Database URL**.
2. Push this repository to GitHub (`git push -u origin main`).
3. Deploy `app.py` on [Streamlit Community Cloud](https://share.streamlit.io/) and add to **Advanced settings -> Secrets**:
   ```toml
   DATABASE_URL = "postgresql://USER:PASSWORD@HOST.oregon-postgres.render.com/DBNAME?sslmode=require"
   ADMIN_EMAILS = "your_email@example.com"
   ```
   Optional Secrets in `.env.example`: `COINGECKO_API_KEY`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`.
