# CryptoLens — Understand Cryptocurrency Market Behavior

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit%20Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://cryptolens12345.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.50%2B-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![PostgreSQL](https://img.shields.io/badge/Database-Render%20PostgreSQL%20%7C%20SQLite-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://render.com/)
[![Plotly](https://img.shields.io/badge/Charts-Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)](https://plotly.com/)

> **Live Application:** [https://cryptolens12345.streamlit.app/](https://cryptolens12345.streamlit.app/)  
> **Repository:** [https://github.com/suryakiran-mundru/cryptolens](https://github.com/suryakiran-mundru/cryptolens)

> **Disclaimer:** CryptoLens displays periodic market API updates and historical analytics strictly for learning and market observation. Historical volatility and returns do not predict future performance, and nothing presented in this application is financial or investment advice.

---

## Table of Contents

1. [Project Title](#1-project-title)
2. [Project Overview](#2-project-overview)
3. [Problem Statement](#3-problem-statement)
4. [Objectives](#4-objectives)
5. [Features](#5-features)
6. [Technologies Used](#6-technologies-used)
7. [Project Architecture](#7-project-architecture)
8. [How the Project Works](#8-how-the-project-works)
9. [Installation and Setup](#9-installation-and-setup)
10. [Project Folder Structure](#10-project-folder-structure)
11. [Screenshots](#11-screenshots)
12. [Live Demo](#12-live-demo)
13. [Future Enhancements](#13-future-enhancements)
14. [Advantages](#14-advantages)
15. [Author](#15-author)

---

## 1. Project Title

**CryptoLens — Understand Cryptocurrency Market Behavior**

---

## 2. Project Overview

**CryptoLens** is a responsive, web-based cryptocurrency market analytics dashboard built with **Python** and **Streamlit**. It brings together live batched market pricing, historical price analysis, daily-return volatility, trading volume comparisons, normalized two-coin performance comparisons, a persistent **Watchlist**, and **85-currency** live conversion inside a clean, lightweight interface.

Instead of switching across multiple platforms to interpret how a cryptocurrency is behaving, users can sign in (or continue as a guest), search for any coin with instant logo-backed suggestions, choose **7 Days**, **30 Days**, or a **Custom** date range (up to 365 days), and explore clear visual insights immediately.

---

## 3. Problem Statement

Looking only at a cryptocurrency's current price provides very little context about its actual market behavior. Beginners and everyday users often struggle with:

- **Price movement context:** It is hard to tell from a single price whether a coin is up, down, near its recent high, or recovering from a drop.
- **Market volatility:** Raw price charts do not directly quantify how widely day-to-day percentage returns have fluctuated.
- **Trading volume interpretation:** Large dollar volume numbers are difficult to evaluate without comparing them against recent historical averages.
- **Cross-coin comparison:** Comparing two coins with vastly different price scales (for example, Bitcoin vs. Dogecoin or Solana) on the same raw dollar axis hides their true relative percentage performance.
- **Fragmented & slow tools:** Checking prices, conversions, historical trends, and Watchlists across multiple sites is slow and confusing, especially on mobile devices.

CryptoLens centralizes these core market-observation workflows into one fast, beginner-friendly dashboard.

---

## 4. Objectives

- Collect periodic live and historical cryptocurrency market data from reliable public APIs without hardcoding sample prices.
- Present **1-hour**, **24-hour**, and **7-day** percentage changes, market capitalization, trading volume, and **7-day area sparklines** in a clean dashboard.
- Calculate and explain **percentage price change**, **historical daily-return volatility**, **volume ratio**, and **normalized two-coin comparisons** using plain English.
- Allow users to analyze **7 Days**, **30 Days**, or a **Custom** start/end date range (up to 365 days).
- Provide secure user accounts (`bcrypt` password hashing + optional 14-day Remember-Me sessions), **Guest Mode**, and persistent **Watchlist** storage.
- Support real-time numeric conversion across **85 world currencies** (including `USD` and `INR`) using live foreign-exchange rates.
- Optimize loading speed and API efficiency through batch requests, `@st.cache_data`, `@st.cache_resource`, and `@st.fragment` partial auto-refreshing.

---

## 5. Features

### User Login and Authentication
- **Sign In & Create Account** tabs with clean light-fintech card styling (`src/views/auth_view.py`, `src/auth.py`).
- Passwords hashed securely with **`bcrypt`** (12 rounds) — plaintext passwords are never stored.
- Input validation for email format, username rules (`3–30` characters), password confirmation, and password strength (minimum 8 characters, at least 1 letter and 1 number).
- **Show / Hide password** toggle on both Sign In and Create Account forms.
- **Remember me for 14 days** using database-backed random session tokens (`user_sessions` table) persisted via URL query parameter (`?session=...`).
- **Continue as Guest** option so visitors can explore live market analytics immediately without creating an account.

### Dashboard / Home Page (`Market Overview`)
- Clean left sidebar with brand header, `GENERAL` navigation (`Market Overview`, `Price Analysis`, `Volatility Analysis`, `Volume Analysis`, `Coin Comparison`), live **WATCHLIST**, **Display Currency** selector, and **Sign In / Logout** controls.
- Top **Search bar** with live clickable **Search Suggestions** (showing each coin's logo, name, symbol, and **Analyze** button) powered by local instant matching plus CoinGecko `/search`.
- **3 Featured Coin Cards** (`Solana (SOL)`, `Bitcoin (BTC)`, `Ethereum (ETH)`) displaying official logo, live price, `24h %` pill (`↗` / `↘`), short movement description (`Strong bullish move`, `Slight dip`, etc.), and a gradient-filled 7-day SVG area sparkline.
- **Tabbed Market Table** (`☆ Top`, `🚀 Trending`, `👁 Most visited`, and `Filter & Sort` toggle) displaying `#`, `Asset` (with official logo), `Price (<currency>)`, `01h %`, `24h %`, `07d %`, Watchlist star (`☆` / `★`), and quick `↗` open-in-analysis button.

### Live Cryptocurrency Prices
- Batched live market data for **11 curated popular coins** (`BTC`, `ETH`, `USDT`, `SOL`, `BNB`, `XRP`, `DOGE`, `ADA`, `AVAX`, `LINK`, `DOT`) plus any coins added via search or Watchlist — fetched in **1 CoinGecko `/coins/markets` request**.
- **Automatic periodic refresh** every **60 seconds** using `@st.fragment(run_every=60)` so live prices refresh without rerunning the entire page.
- Manual **`↻ Refresh`** button to clear caches and pull fresh API data on demand.
- Honest freshness status indicator: **`Live Market (API Periodic)`** when fresh (`≤ 180s`) and **`Stale Data (Cached)`** if delayed or serving a prior snapshot during API outages, along with the actual UTC update timestamp.
- Automatic live fallback to **Coinbase Exchange** `/products/{product_id}/stats` (fetched concurrently via `ThreadPoolExecutor`) if CoinGecko is rate-limited or unreachable.

### Cryptocurrency Wishlist
- Star (`☆` / `★`) any coin from the Market Table or **Price Analysis** view to save or remove it from your **Watchlist**.
- Displayed directly in the left sidebar with live coin logo, converted price, `24h %` pill, and quick `↗` open button.
- Stored persistently in **Render PostgreSQL** (or local SQLite when `DATABASE_URL` is unset) using `PRIMARY KEY (client_id, coin_id)` and `ON CONFLICT` deduplication.
- Scoped to `user:<user_id>` for signed-in users, or to a session/URL-linked identifier (`?wl=...`) for guests.

### Volatility Analysis
- Calculates day-to-day percentage returns using NumPy/Pandas and computes **historical volatility** as the sample standard deviation (`ddof=1`) of daily returns.
- Displays **Historical Volatility (%)**, **Largest Single-Day Gain**, **Largest Single-Day Drop**, and **Period Mean Price** in the active currency.
- Includes two interactive Plotly charts:
  - **Daily Return Chart (%)** — green bars for gains, red bars for drops.
  - **Price Fluctuation Chart (% vs. Period Mean)** — shows how far daily prices swung relative to the period average.
- Provides a plain-English rating (`Low`, `Moderate`, or `High Volatility`) and clearly states that historical volatility does not predict future performance.

### Trading Volume Analysis
- Displays **Latest 24h Volume** (or ending daily volume for custom past ranges), **Period Average Volume**, **Previous 7-Day Average**, and **Volume Ratio**.
- Automatically calculates:
  ```text
  Volume Ratio = Current Volume / Average Volume
  ```
- Renders an interactive Plotly bar chart highlighting above-average volume days in blue, with dashed **Period Average** and dotted **Previous 7-Day Average** reference lines.

### Cryptocurrency Comparison
- Select any two cryptocurrencies (**Coin A** and **Coin B**) — including dynamically searched coins — and compare them over **7 Days**, **30 Days**, or a **Custom** date range (up to 365 days).
- Aligns both coins on shared UTC dates and normalizes both series to **0.00%** on the exact same starting date so vastly different price scales remain directly comparable.
- Displays side-by-side comparison cards (with logos, starting price, current price, percentage change), a plain-English leader summary showing the percentage-point spread, and an interactive dual-line Plotly chart.

### Multiple Currency Support
- Converts prices, market capitalizations, trading volumes, KPI cards, and chart axes numerically across **85 world currencies** (prioritizing `USD ($)` and `INR (₹)`, along with `EUR`, `GBP`, `JPY`, `CNY`, `CAD`, `AUD`, `CHF`, `SGD`, `AED`, `SAR`, `KRW`, `BRL`, `MXN`, `PKR`, `BDT`, `LKR`, `NPR`, `IDR`, `MYR`, `THB`, `TRY`, `VND`, `PHP`, and more).
- Powered by live batch FX rates from **`open.er-api.com/v6/latest/USD`** (cached for 30 minutes) with automatic fallback to **`api.frankfurter.app`**.
- Displays the active conversion rate (`1 USD = ...`) in the source bar whenever a non-USD currency is selected.

---

## 6. Technologies Used

Every technology listed below is verified directly from `requirements.txt` and the repository source code:

| Category | Technology | Role in CryptoLens |
| :--- | :--- | :--- |
| **Language** | Python | Core application logic, data ingestion, analytics, and testing. |
| **Web Framework / UI** | Streamlit (`>=1.50.0`) | Frontend layout, sidebar navigation, widgets, `@st.cache_data`, `@st.cache_resource`, and `@st.fragment` auto-refresh. |
| **Data Processing** | Pandas (`>=2.2.0`) & NumPy (`>=1.26.0`) | Time-series sorting/deduplication, date-window slicing, vectorized daily returns, standard deviation, averages, and normalized coin merging. |
| **Visualization** | Plotly (`>=5.22.0`) + Inline SVG | Interactive responsive price, return, fluctuation, volume, and comparison charts (`displayModeBar: False`), plus lightweight SVG 7-day area sparklines. |
| **HTTP Client** | Requests (`>=2.32.0`) | Persistent `requests.Session` HTTP calls with `8s` timeouts to external market and FX APIs. |
| **Market Data APIs** | CoinGecko API (primary) & Coinbase Exchange API (live fallback) | Batched live prices, logos, `1h`/`24h`/`7d` changes, 7-day sparklines, search suggestions, trending IDs, and historical daily price/volume series. |
| **FX Rate APIs** | ExchangeRate-API (`open.er-api.com`) & Frankfurter ECB API (fallback) | Live USD-to-world-currency conversion rates across 85 currencies. |
| **Database** | Render PostgreSQL (`psycopg[binary]>=3.2.0`) / Local SQLite (`sqlite3`) | Persistent storage for `users`, `user_sessions`, `wishlist_items`, and `daily_market_data` candle backups. Automatically uses PostgreSQL when `DATABASE_URL` is configured and SQLite (`data/cryptolens.db`) locally. |
| **Security** | `bcrypt` (`>=4.2.0`) & `secrets` | Password hashing (`rounds=12`) and cryptographically random 14-day session tokens. |
| **Deployment** | Streamlit Community Cloud & Render (`render.yaml`) | Hosts the public Streamlit web application and managed PostgreSQL database. |

---

## 7. Project Architecture

CryptoLens uses a clean modular architecture separating UI views, analytics math, API collection, FX conversion, authentication, and database persistence:

```mermaid
flowchart TB
    User["User (Desktop / Mobile Browser)"] --> UI["Streamlit UI Layer (app.py & src/views/*)"]

    subgraph App["CryptoLens Python Application"]
        UI --> Auth["Authentication Module (src/auth.py · bcrypt)"]
        UI --> Helpers["Shared Controls & State (src/views/helpers.py)"]
        UI --> Charts["Charts & SVG Sparklines (src/ui_charts.py · Plotly)"]
        UI --> Analytics["Vectorized Analytics (src/analytics.py · Pandas/NumPy)"]

        Helpers --> MarketAPI["Market Data Client (src/market_api.py · @st.cache_data)"]
        Helpers --> FX["FX Conversion Service (src/fx_service.py · @st.cache_data)"]
        MarketAPI --> Coinbase["Coinbase Fallback Client (src/coinbase_client.py)"]
        Auth --> DB["MarketRepository (src/database.py · @st.cache_resource)"]
        Helpers --> DB
        MarketAPI --> DB
    end

    MarketAPI --> CG["CoinGecko REST API"]
    Coinbase --> CB["Coinbase Exchange REST API"]
    FX --> ER["ExchangeRate-API / Frankfurter ECB"]
    DB --> PG["Render PostgreSQL (via DATABASE_URL)"]
    DB -. "Local Dev Fallback" .-> SQLite["SQLite (data/cryptolens.db)"]
```

### Database Tables (`src/database.py`)
- **`daily_market_data`** — Stores historical daily OHLCV candles from Coinbase Exchange (`PRIMARY KEY (product_id, trade_date)`).
- **`wishlist_items`** — Stores saved Watchlist coins without duplicates (`PRIMARY KEY (client_id, coin_id)`).
- **`users`** — Stores registered user accounts with `bcrypt` password hashes (`user_id`, `username`, `full_name`, `email`, `password_hash`, `created_at`).
- **`user_sessions`** — Stores 14-day Remember-Me session tokens (`session_token`, `user_id`, `expires_at`, `created_at`).

---

## 8. How the Project Works

1. **Startup & Session Check:** `app.py` initializes session state, connects to the cached `MarketRepository` (`@st.cache_resource`), and checks for a valid `?session=...` Remember-Me token.
2. **Authentication or Guest Entry:** New visitors see the **Sign In / Create Account** page with an option to **Continue as Guest**. Signing in loads the user's persistent Watchlist from the database.
3. **Batched Market & FX Loading:** `Market Overview` fetches prices, logos, `1h`/`24h`/`7d` changes, market caps, 24h volumes, and 7-day sparklines for all featured and Watchlist coins in **one** cached CoinGecko request (`TTL = 45s`). Selecting another currency fetches USD exchange rates in **one** cached request (`TTL = 1800s`).
4. **Automatic Periodic Refresh:** The live market overview fragment (`@st.fragment(run_every=60)`) updates prices every 60 seconds without reloading the whole app. If CoinGecko fails or rate-limits, CryptoLens falls back concurrently to Coinbase Exchange live stats and marks stale cached data visibly.
5. **Search & Dynamic Analysis:** Typing in the search bar triggers instant local matching and cached CoinGecko `/search` suggestions (`TTL = 300s`). Clicking **Analyze** on any coin opens **Price Analysis** and makes that coin available across **Volatility**, **Volume**, and **Coin Comparison**.
6. **Analytical Computation:** `src/analytics.py` fetches historical daily data (`TTL = 300s`), slices the selected **7 Days**, **30 Days**, or **Custom** date range, applies the active live FX multiplier, and computes metrics with Pandas and NumPy.
7. **Interactive Visualization:** `src/ui_charts.py` renders lightweight SVG sparklines for cards and responsive Plotly charts (`displayModeBar: False`, `dragmode=False` for smooth mobile scrolling) for analysis sections.

---

## 9. Installation and Setup

### Prerequisites
- Python `3.11+`
- `git`

### Clone the Repository

```bash
git clone https://github.com/suryakiran-mundru/cryptolens.git
cd cryptolens
```

### Create a Virtual Environment & Install Dependencies

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configure Environment Variables (Optional)

Copy `.env.example` if you want to connect **Render PostgreSQL** or add an optional **CoinGecko Demo API Key**:

```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST.oregon-postgres.render.com/DATABASE?sslmode=require
COINGECKO_API_KEY=your_optional_coingecko_key
```

> Without `DATABASE_URL`, CryptoLens automatically creates and uses a local SQLite database at `data/cryptolens.db`.

### Run the Application

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

### Run Unit Tests

```bash
python -m unittest discover -s tests -v
```

---

## 10. Project Folder Structure

```text
cryptolens/
├── .streamlit/
│   └── config.toml                 # Light fintech theme & Streamlit server settings
├── src/
│   ├── __init__.py
│   ├── analytics.py                # Vectorized price, volatility, volume & comparison math
│   ├── auth.py                     # bcrypt registration, login & Remember-Me sessions
│   ├── coinbase_client.py          # Coinbase Exchange daily OHLCV API client & parser
│   ├── config.py                   # Popular coins, logos, 85 currencies, TTLs & nav config
│   ├── database.py                 # Render PostgreSQL / SQLite MarketRepository & Wishlist CRUD
│   ├── fx_service.py               # Live USD FX rate fetcher & currency context
│   ├── market_api.py               # Batched CoinGecko client, search, trending & fallbacks
│   ├── ui_charts.py                # Coin logos, SVG sparklines, KPI cards & Plotly charts
│   └── views/
│       ├── __init__.py
│       ├── auth_view.py            # Sign In / Create Account / Guest UI
│       ├── coin_comparison.py      # Two-coin normalized comparison (7D / 30D / Custom)
│       ├── helpers.py              # Shared selectors, custom date picker, Wishlist cache
│       ├── market_overview.py      # Home page (search, 3 sparkline cards, market table)
│       ├── price_analysis.py       # Historical price analysis view
│       ├── volatility_analysis.py  # Daily returns & volatility analysis view
│       └── volume_analysis.py      # Trading volume & Volume Ratio view
├── tests/
│   ├── __init__.py
│   └── test_analytics_and_db.py    # Unit tests (auth, FX, caching, Wishlist, custom ranges)
├── .env.example                    # Example environment variables
├── .gitignore                      # Excludes .venv, data/, .env, secrets & cache files
├── README.md                       # Project documentation
├── app.py                          # Main Streamlit entrypoint, CSS & sidebar navigation
├── render.yaml                     # Render Blueprint for PostgreSQL + web service
└── requirements.txt                # Python dependencies
```

---

## 11. Screenshots

Replace the placeholder paths below with your captured screenshots (for example, inside a `docs/screenshots/` folder):

| View | Screenshot |
| :--- | :--- |
| **Login & Registration Page** | ![Login Page](docs/screenshots/login.png) |
| **Market Overview (Home Page)** | ![Market Overview](docs/screenshots/market_overview.png) |
| **Price Analysis** | ![Price Analysis](docs/screenshots/price_analysis.png) |
| **Volatility Analysis** | ![Volatility Analysis](docs/screenshots/volatility_analysis.png) |
| **Volume Analysis** | ![Volume Analysis](docs/screenshots/volume_analysis.png) |
| **Coin Comparison (7D / 30D / Custom)** | ![Coin Comparison](docs/screenshots/coin_comparison.png) |

---

## 12. Live Demo

Explore the deployed public dashboard here:

**🔗 [https://cryptolens12345.streamlit.app/](https://cryptolens12345.streamlit.app/)**

*(No installation required — you can sign in, create an account, or click **Continue as Guest** to explore live market data.)*

---

## 13. Future Enhancements

- **Email Verification & Password Reset:** Connect an SMTP provider so users can verify emails and recover forgotten passwords.
- **Custom Price Alerts:** Allow signed-in users to set target price thresholds (`above` / `below`) and receive notifications when crossed.
- **Portfolio Tracking:** Add multi-asset holdings tracking with cost basis, live valuation, and unrealized profit/loss summaries.
- **OHLC Candlestick Charts:** Add optional candlestick chart views alongside the line chart in Price Analysis.
- **WebSocket Price Streaming:** Upgrade from periodic REST polling to real-time WebSocket ticks for supported exchanges.
- **Exportable Reports:** Enable downloading price, volatility, and comparison summaries as CSV or PDF reports.

---

## 14. Advantages

- **Beginner-Friendly Insights:** Every section answers one clear question in plain English without overwhelming technical jargon.
- **Accurate Multi-Currency Support:** Numerically converts prices, market caps, volumes, and charts across 85 currencies using live FX rates rather than only changing currency symbols.
- **Fast & API-Efficient:** Single batched CoinGecko requests, strict `8s` timeouts, `@st.cache_data`, `@st.cache_resource` DB connection reuse, inline SVG sparklines, and `@st.fragment` auto-refresh keep navigation snappy.
- **Fair Cross-Scale Comparison:** Normalizing Coin A and Coin B to `0.00%` on the same starting date makes comparing high-price and sub-dollar coins effortless.
- **Flexible Time Windows:** Analyze **7 Days**, **30 Days**, or any **Custom** start/end date range up to 365 days.
- **Reliable Fallbacks:** Graceful Coinbase Exchange live fallback and database historical backup keep the app resilient during rate limits or API outages.
- **Zero-Barrier Deployment:** Ready out of the box for both **Streamlit Community Cloud** and **Render PostgreSQL** (`render.yaml`).

---

## 15. Author

**Surya Kiran Mundru**

- **GitHub:** [https://github.com/suryakiran-mundru](https://github.com/suryakiran-mundru)
- **Project Repository:** [https://github.com/suryakiran-mundru/cryptolens](https://github.com/suryakiran-mundru/cryptolens)
- **Live Demo:** [https://cryptolens12345.streamlit.app/](https://cryptolens12345.streamlit.app/)

---

*Built with Python, Streamlit, Pandas, NumPy, Plotly, CoinGecko API, Coinbase Exchange API, and Render PostgreSQL.*
