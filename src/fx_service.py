"""Live foreign-exchange (FX) rate provider for accurate multi-currency conversion."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests
import streamlit as st

from src.config import API_TIMEOUT_SECONDS, FX_CACHE_TTL_SECONDS, SUPPORTED_CURRENCIES

ER_API_USD_URL = "https://open.er-api.com/v6/latest/USD"
FRANKFURTER_USD_URL = "https://api.frankfurter.app/latest?from=USD"

_FX_SESSION = requests.Session()
_FX_SESSION.headers.update({"Accept": "application/json", "User-Agent": "CryptoLens/3.1"})


class FXRateError(RuntimeError):
    """Raised when live currency exchange rates cannot be fetched."""


@st.cache_data(ttl=FX_CACHE_TTL_SECONDS, show_spinner=False)
def fetch_usd_exchange_rates() -> dict[str, Any]:
    """Fetch live USD -> world currency exchange rates in a single batch API call."""
    fetched_at = datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC")

    # Primary: open.er-api.com covers 160+ world currencies including INR, PKR, BDT, ZWG, etc.
    try:
        resp = _FX_SESSION.get(ER_API_USD_URL, timeout=API_TIMEOUT_SECONDS)
        if resp.status_code == 200:
            payload = resp.json()
            rates = payload.get("rates") or {}
            if isinstance(rates, dict) and "INR" in rates and "EUR" in rates:
                clean_rates = {str(k).upper(): float(v) for k, v in rates.items() if v}
                clean_rates["USD"] = 1.0
                return {
                    "rates": clean_rates,
                    "source": "ExchangeRate-API (Live)",
                    "updated_at": fetched_at,
                }
    except (requests.RequestException, ValueError, TypeError):
        pass

    # Fallback: Frankfurter ECB rates for major currencies
    try:
        resp = _FX_SESSION.get(FRANKFURTER_USD_URL, timeout=API_TIMEOUT_SECONDS)
        if resp.status_code == 200:
            payload = resp.json()
            rates = payload.get("rates") or {}
            if isinstance(rates, dict) and rates:
                clean_rates = {str(k).upper(): float(v) for k, v in rates.items() if v}
                clean_rates["USD"] = 1.0
                return {
                    "rates": clean_rates,
                    "source": "Frankfurter ECB (Live)",
                    "updated_at": fetched_at,
                }
    except (requests.RequestException, ValueError, TypeError):
        pass

    raise FXRateError(
        "Unable to fetch live foreign exchange rates right now. Displaying USD ($) values."
    )


def get_currency_context(currency_code: str) -> dict[str, Any]:
    """Return currency symbol, name, and live USD conversion multiplier."""
    code = (currency_code or "USD").upper()
    if code not in SUPPORTED_CURRENCIES:
        code = "USD"
    name, symbol = SUPPORTED_CURRENCIES[code]

    if code == "USD":
        return {
            "code": "USD",
            "name": name,
            "symbol": symbol,
            "rate": 1.0,
            "fx_source": "Base USD",
            "fx_updated_at": "",
            "fx_warning": None,
        }

    try:
        fx_data = fetch_usd_exchange_rates()
        rate = fx_data["rates"].get(code)
        if rate is None or rate <= 0:
            return {
                "code": "USD",
                "name": SUPPORTED_CURRENCIES["USD"][0],
                "symbol": SUPPORTED_CURRENCIES["USD"][1],
                "rate": 1.0,
                "fx_source": fx_data["source"],
                "fx_updated_at": fx_data["updated_at"],
                "fx_warning": f"Live FX rate for {code} is unavailable from the provider; showing USD ($).",
            }
        return {
            "code": code,
            "name": name,
            "symbol": symbol,
            "rate": float(rate),
            "fx_source": fx_data["source"],
            "fx_updated_at": fx_data["updated_at"],
            "fx_warning": None,
        }
    except FXRateError as exc:
        return {
            "code": "USD",
            "name": SUPPORTED_CURRENCIES["USD"][0],
            "symbol": SUPPORTED_CURRENCIES["USD"][1],
            "rate": 1.0,
            "fx_source": "Base USD",
            "fx_updated_at": "",
            "fx_warning": str(exc),
        }
