"""Comprehensive unit, FX conversion, Wishlist, caching, and API tests for CryptoLens."""

from __future__ import annotations

import math
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import requests

from src.analytics import (
    compute_coin_comparison,
    compute_price_analysis,
    compute_volatility_analysis,
    compute_volume_analysis,
    format_compact_money,
    format_money,
)
from src.auth import (
    AuthError,
    authenticate_user,
    create_remember_session,
    register_user,
    resolve_remember_session,
    revoke_remember_session,
    verify_password,
)
from src.coinbase_client import CoinbaseAPIError, parse_coinbase_candles
from src.config import POPULAR_COINS, SUPPORTED_CURRENCIES
from src.database import MarketRepository, normalize_postgres_url
from src.fx_service import fetch_usd_exchange_rates, get_currency_context
from src.market_api import (
    MarketAPIError,
    compute_freshness_status,
    fetch_batch_market_data,
    fetch_coin_history,
    fetch_market_overview,
    search_cryptocurrencies,
)
from src.ui_charts import (
    build_comparison_chart,
    build_daily_returns_chart,
    build_fluctuation_chart,
    build_price_chart,
    build_volume_chart,
    render_coin_logo_html,
    render_comparison_cards_html,
    render_kpi_grid_html,
    render_sparkline_svg,
)


def _make_history_df(
    days: int = 38, start_price: float = 100.0, base_vol: float = 1_000_000.0
) -> pd.DataFrame:
    base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc).date()
    rows = []
    for i in range(days):
        price = start_price * (1.0 + 0.01 * i + (0.02 if i % 2 == 0 else -0.01))
        vol = base_vol * (1.5 if i == days - 1 else 1.0)
        rows.append(
            {
                "trade_date": base_dt + timedelta(days=i),
                "close_usd": round(price, 4),
                "volume_usd": round(vol, 2),
            }
        )
    return pd.DataFrame(rows)


class CryptoLensLiveAndSpeedTests(unittest.TestCase):
    def test_supported_coins_and_all_requested_currencies(self):
        symbols = {c["symbol"] for c in POPULAR_COINS}
        for required in ("BTC", "ETH", "USDT", "SOL", "BNB", "XRP", "DOGE"):
            self.assertIn(required, symbols)

        for code in (
            "USD", "INR", "EUR", "GBP", "JPY", "CNY", "CAD", "AUD", "CHF", "SGD",
            "AED", "SAR", "KRW", "RUB", "BRL", "MXN", "ZAR", "NZD", "PKR", "BDT",
            "LKR", "NPR", "IDR", "MYR", "THB", "TRY", "VND", "PHP", "AFN", "QAR",
            "KWD", "BHD", "OMR", "ILS", "ARS", "ALL", "DZD", "AOA", "AMD", "AZN",
            "BSD", "BBD", "BYN", "BTN", "BOB", "BWP", "KHR", "CLP", "COP", "CRC",
            "CZK", "DKK", "EGP", "ETB", "GHS", "HKD", "HUF", "ISK", "IRR", "IQD",
            "JMD", "JOD", "KZT", "KES", "LBP", "LYD", "MVR", "MUR", "MAD", "MMK",
            "NGN", "NOK", "PYG", "PEN", "PLN", "RON", "RSD", "SEK", "TZS", "TND",
            "UAH", "UYU", "VES", "ZMW", "ZWG",
        ):
            self.assertIn(code, SUPPORTED_CURRENCIES)

    def test_price_analysis_with_fx_and_live_price(self):
        df = _make_history_df(days=38, start_price=100.0)
        res_usd = compute_price_analysis(df, 30, fx_rate=1.0, live_price_usd=150.0)
        res_inr = compute_price_analysis(df, 30, fx_rate=90.0, live_price_usd=150.0)

        self.assertTrue(res_usd["uses_live_price"])
        self.assertAlmostEqual(res_usd["current_price"], 150.0, places=4)
        self.assertAlmostEqual(res_inr["current_price"], 150.0 * 90.0, places=4)
        self.assertAlmostEqual(res_usd["percentage_change"], res_inr["percentage_change"], places=6)

    def test_volatility_analysis_math_and_interpretation(self):
        base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc).date()
        df = pd.DataFrame(
            [
                {"trade_date": base_dt + timedelta(days=0), "close_usd": 100.0, "volume_usd": 1000.0},
                {"trade_date": base_dt + timedelta(days=1), "close_usd": 110.0, "volume_usd": 1000.0},
                {"trade_date": base_dt + timedelta(days=2), "close_usd": 99.0, "volume_usd": 1000.0},
                {"trade_date": base_dt + timedelta(days=3), "close_usd": 108.9, "volume_usd": 1000.0},
            ]
        )
        res = compute_volatility_analysis(df, 7, fx_rate=90.0)
        expected_sd = math.sqrt(400.0 / 3.0)
        self.assertAlmostEqual(res["volatility_pct"], expected_sd, places=5)
        self.assertEqual(res["level"], "High Volatility")

    def test_volume_analysis_ratio_and_fx_conversion(self):
        df = _make_history_df(days=38, start_price=100.0, base_vol=2_000_000.0)
        res = compute_volume_analysis(df, 30, fx_rate=90.0, live_volume_usd=3_000_000.0)
        self.assertAlmostEqual(res["current_volume"], 3_000_000.0 * 90.0, places=2)
        self.assertAlmostEqual(res["previous_7d_avg"], 2_000_000.0 * 90.0, places=2)
        self.assertTrue(res["uses_live_volume"])
        expected_ratio = res["current_volume"] / res["average_volume"]
        self.assertAlmostEqual(res["volume_ratio"], expected_ratio, places=6)

    def test_two_coin_normalized_comparison(self):
        df_a = _make_history_df(days=35, start_price=90000.0)
        df_b = _make_history_df(days=35, start_price=0.25)
        cmp_res = compute_coin_comparison(
            df_a, df_b, "BTC", "DOGE", 30, fx_rate=90.0, live_price_a_usd=95000.0, live_price_b_usd=0.60
        )
        self.assertAlmostEqual(cmp_res["merged_df"]["pct_a"].iloc[0], 0.0, places=9)
        self.assertAlmostEqual(cmp_res["merged_df"]["pct_b"].iloc[0], 0.0, places=9)
        self.assertEqual(cmp_res["winner_symbol"], "DOGE")

    def test_db_persistence_and_duplicate_safe_wishlist(self):
        base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc)
        raw = [
            [int((base_dt + timedelta(days=i)).timestamp()), 95.0, 105.0, 99.0, 100.0 + i, 500.0]
            for i in range(10)
        ]
        parsed = parse_coinbase_candles(raw, "BTC-USD", "BTC")

        with tempfile.TemporaryDirectory() as tmpdir:
            repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "test.db")
            repo.init_schema()
            self.assertEqual(repo.upsert_candles(parsed), 10)
            loaded = repo.get_coin_history("BTC-USD", limit_days=30)
            self.assertEqual(len(loaded), 10)

            # Wishlist duplicate prevention & toggle
            repo.add_wishlist_coin("client_1", "bitcoin", "BTC", "Bitcoin")
            repo.add_wishlist_coin("client_1", "bitcoin", "BTC", "Bitcoin")
            wl = repo.get_wishlist("client_1")
            self.assertEqual(len(wl), 1)
            self.assertFalse(repo.toggle_wishlist_coin("client_1", "bitcoin", "BTC", "Bitcoin"))
            self.assertEqual(len(repo.get_wishlist("client_1")), 0)
            self.assertTrue(repo.toggle_wishlist_coin("client_1", "solana", "SOL", "Solana"))
            self.assertEqual(len(repo.get_wishlist("client_1")), 1)
            repo.close()

        self.assertEqual(
            normalize_postgres_url("postgres://u:p@dpg-123.oregon-postgres.render.com/db"),
            "postgresql://u:p@dpg-123.oregon-postgres.render.com/db?sslmode=require",
        )

    def test_chart_sparkline_and_fx_formatting(self):
        df = _make_history_df(days=38, start_price=100.0)
        price_res = compute_price_analysis(df, 30, fx_rate=90.0)
        volat_res = compute_volatility_analysis(df, 30, fx_rate=90.0)
        vol_res = compute_volume_analysis(df, 30, fx_rate=90.0)
        cmp_res = compute_coin_comparison(df, df, "BTC", "ETH", 30, fx_rate=90.0)

        self.assertEqual(len(build_price_chart(price_res["series_df"], "Bitcoin", True, "₹").data), 1)
        self.assertEqual(len(build_daily_returns_chart(volat_res["series_df"]).data), 1)
        self.assertEqual(len(build_fluctuation_chart(volat_res["series_df"]).data), 1)
        self.assertEqual(
            len(build_volume_chart(vol_res["series_df"], vol_res["average_volume"], vol_res["previous_7d_avg"], "₹").data),
            3,
        )
        self.assertEqual(len(build_comparison_chart(cmp_res["merged_df"], "BTC", "ETH", "₹").data), 2)

        svg = render_sparkline_svg([100.0, 102.0, 105.0, 104.0, 108.0], is_positive=True)
        self.assertIn("<svg", svg)
        self.assertIn("<polyline", svg)

        self.assertEqual(format_money(10.0, symbol="₹", rate=90.0), "₹900.00")
        self.assertEqual(format_compact_money(2_000_000.0, symbol="₹", rate=90.0), "₹180.00M")

        html_cards = render_kpi_grid_html(
            [{"title": "Price", "value": "₹900.00", "badge_text": "+1%", "badge_tone": "pos", "subtitle": "INR"}]
        )
        self.assertIn("cl-kpi-card", html_cards)
        cmp_html = render_comparison_cards_html(
            {"label": "BTC", "start_price": "₹100", "current_price": "₹110", "pct_change": 10.0},
            {"label": "ETH", "start_price": "₹50", "current_price": "₹45", "pct_change": -10.0},
            30,
        )
        self.assertIn("cl-cmp-card", cmp_html)

    def test_batch_api_caching_fx_conversion_and_stale_detection(self):
        fetch_batch_market_data.clear()
        fetch_coin_history.clear()
        fetch_usd_exchange_rates.clear()

        class FakeResp:
            status_code = 200

            def __init__(self, payload):
                self._payload = payload

            def json(self):
                return self._payload

        fake_market_payload = [
            {
                "id": "bitcoin",
                "symbol": "btc",
                "name": "Bitcoin",
                "market_cap_rank": 1,
                "current_price": 85000.0,
                "price_change_percentage_24h": 2.5,
                "market_cap": 1_680_000_000_000,
                "total_volume": 32_000_000_000,
                "sparkline_in_7d": {"price": [82000.0, 83500.0, 85000.0]},
                "last_updated": "2026-12-18T05:30:00Z",
            },
            {
                "id": "tether",
                "symbol": "usdt",
                "name": "Tether",
                "market_cap_rank": 3,
                "current_price": 1.0,
                "price_change_percentage_24h": 0.01,
                "market_cap": 138_000_000_000,
                "total_volume": 60_000_000_000,
                "sparkline_in_7d": {"price": [1.0, 1.0, 1.0]},
                "last_updated": "2026-12-18T05:30:00Z",
            },
        ]
        # Single batch call cached across repeated reads
        with patch("src.market_api._HTTP.get", return_value=FakeResp(fake_market_payload)) as mock_get:
            first = fetch_market_overview()
            second = fetch_market_overview()
            self.assertEqual(mock_get.call_count, 1)
            self.assertEqual(len(first["by_id"]["bitcoin"]["sparkline_7d"]), 3)
            self.assertIn("tether", second["by_id"])
            self.assertFalse(compute_freshness_status(first)["is_stale"])

        # Stale status when flagged or aged
        self.assertTrue(compute_freshness_status({"is_stale": True, "fetched_epoch": 1e12})["is_stale"])

        # FX batch rate caching
        fake_fx = {"rates": {"USD": 1.0, "INR": 92.5, "EUR": 0.92}}
        with patch("src.fx_service._FX_SESSION.get", return_value=FakeResp(fake_fx)) as mock_fx:
            ctx = get_currency_context("INR")
            ctx2 = get_currency_context("EUR")
            self.assertEqual(mock_fx.call_count, 1)
            self.assertAlmostEqual(ctx["rate"], 92.5, places=3)
            self.assertEqual(ctx["symbol"], "₹")
            self.assertAlmostEqual(ctx2["rate"], 0.92, places=3)

        # Graceful error when all APIs fail
        fetch_batch_market_data.clear()
        with patch("src.market_api._HTTP.get", side_effect=requests.Timeout("timeout")):
            with self.assertRaises(MarketAPIError):
                fetch_market_overview()

        fetch_coin_history.clear()
        with patch("src.market_api._HTTP.get", side_effect=requests.Timeout("timeout")):
            with patch("src.market_api.fetch_coinbase_daily_candles", side_effect=CoinbaseAPIError("down")):
                with patch("src.market_api._load_db_history_safely", return_value=None):
                    with self.assertRaises(MarketAPIError):
                        fetch_coin_history("bitcoin")

    def test_custom_date_range_and_coin_logos(self):
        # Every curated coin has a logo URL
        for coin in POPULAR_COINS:
            self.assertTrue(coin.get("logo", "").startswith("https://"), f"Missing logo for {coin['symbol']}")

        logo_html = render_coin_logo_html(POPULAR_COINS[0]["logo"], "BTC", "Bitcoin", size=28)
        self.assertIn("<img", logo_html)
        self.assertIn("Bitcoin logo", logo_html)

        # Custom 15-day date window inside 38-day series
        df = _make_history_df(days=38, start_price=100.0, base_vol=1_000_000.0)
        start_d = df["trade_date"].iloc[10]
        end_d = df["trade_date"].iloc[25]
        p_custom = compute_price_analysis(df, start_date=start_d, end_date=end_d)
        self.assertEqual(p_custom["start_date"], start_d)
        self.assertEqual(p_custom["end_date"], end_d)
        self.assertEqual(p_custom["period_days"], 15)

        v_custom = compute_volatility_analysis(df, start_date=start_d, end_date=end_d)
        self.assertEqual(v_custom["start_date"], start_d)
        self.assertEqual(v_custom["end_date"], end_d)

        vol_custom = compute_volume_analysis(df, start_date=start_d, end_date=end_d)
        self.assertEqual(vol_custom["start_date"], start_d)
        self.assertEqual(vol_custom["end_date"], end_d)

        cmp_custom = compute_coin_comparison(
            df, df, "BTC", "ETH", start_date=start_d, end_date=end_d
        )
        self.assertEqual(cmp_custom["start_date"], start_d)
        self.assertEqual(cmp_custom["end_date"], end_d)
        self.assertEqual(cmp_custom["period_days"], 15)

        # Invalid custom date range raises ValueError cleanly
        with self.assertRaises(ValueError):
            compute_coin_comparison(df, df, "BTC", "ETH", start_date=end_d, end_date=start_d)

        # Search suggestions match local popular coins & CoinGecko fallback
        search_cryptocurrencies.clear()
        sugs = search_cryptocurrencies("bit", limit=4)
        self.assertTrue(any(s["id"] == "bitcoin" and s["thumb"].startswith("https://") for s in sugs))

        fetch_batch_market_data.clear()
        fetch_coin_history.clear()
        fetch_usd_exchange_rates.clear()
        search_cryptocurrencies.clear()

    def test_auth_register_login_bcrypt_and_remember_session(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "auth.db")
            repo.init_schema()

            user = register_user(
                repo,
                username="surya_dev",
                full_name="Surya Kiran",
                email="Surya@Example.com",
                password="Password123",
                confirm_password="Password123",
            )
            self.assertEqual(user["email"], "surya@example.com")

            raw = repo.query_one(
                "SELECT password_hash FROM users WHERE user_id = {p}", (user["user_id"],)
            )
            self.assertTrue(raw["password_hash"].startswith("$2"))
            self.assertTrue(verify_password("Password123", raw["password_hash"]))

            logged_in = authenticate_user(repo, "surya_dev", "Password123")
            self.assertEqual(logged_in["user_id"], user["user_id"])

            with self.assertRaises(AuthError):
                authenticate_user(repo, "surya_dev", "WrongPass99")

            token = create_remember_session(repo, user["user_id"])
            self.assertEqual(resolve_remember_session(repo, token)["user_id"], user["user_id"])
            revoke_remember_session(repo, token)
            self.assertIsNone(resolve_remember_session(repo, token))
            repo.close()


if __name__ == "__main__":
    unittest.main()
