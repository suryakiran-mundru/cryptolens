# CryptoLens

> **Understand Cryptocurrency Market Behavior.**

CryptoLens is a fast, beginner-friendly, dark-fintech cryptocurrency analytics dashboard built with **Python**, **Streamlit**, **Pandas**, **NumPy**, and **Plotly**.

## Core Features

- **Login, Registration & Guest Access** (`src/views/auth_view.py`, `src/auth.py`):
  `bcrypt`-hashed accounts, 14-day Remember-Me sessions, user-scoped Wishlist persistence, and instant Guest access.
- **1. Market Overview** — *What is happening in the cryptocurrency market?*
  Live batched prices, official coin logos, 24h changes, market capitalization, 24h volume, 7-day SVG mini sparklines, interactive cryptocurrency search suggestions, multi-currency conversion (`USD`, `INR`, and 83+ currencies), and `60s` `@st.fragment` auto-refresh.
- **2. Price Analysis** — *How has the cryptocurrency price changed?*
  `7 Days`, `30 Days`, and `Custom` date-range historical price chart, starting price, latest price, high/low, and automatic percentage change.
- **3. Volatility Analysis** — *How much has the cryptocurrency price fluctuated?*
  Daily returns, historical volatility (standard deviation of daily returns), daily return & price fluctuation charts, and beginner-friendly interpretation.
- **4. Volume Analysis** — *How active is cryptocurrency trading?*
  Daily trading volume bar chart, period average, comparison with the previous 7-day average, and `Volume Ratio = Current Volume / Average Volume`.
- **5. Coin Comparison** — *Which of the two cryptocurrencies performed better during the selected period?*
  Compares Coin A and Coin B across `7 Days`, `30 Days`, or a `Custom` date range, normalized to `0.00%` on the exact same starting date.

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
