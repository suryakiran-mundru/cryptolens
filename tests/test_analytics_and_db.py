"""Comprehensive unit & integration tests for redesigned CryptoLens."""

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
    format_compact_usd,
    format_usd,
)
from src.coinbase_client import CoinbaseAPIError, parse_coinbase_candles
from src.database import MarketRepository, normalize_postgres_url
from src.market_api import MarketAPIError, fetch_coin_history, fetch_market_overview
from src.ui_charts import (
    build_comparison_chart,
    build_daily_returns_chart,
    build_fluctuation_chart,
    build_price_chart,
    build_volume_chart,
    render_comparison_cards_html,
    render_kpi_grid_html,
)


def _make_history_df(days: int = 38, start_price: float = 100.0, base_vol: float = 1_000_000.0) -> pd.DataFrame:
    base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc).date()
    rows = []
    for i in range(days):
        # Alternating mild waves so daily returns & volatility are non-zero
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


class CryptoLensRedesignedTests(unittest.TestCase):
    def test_price_analysis_7d_and_30d(self):
        df = _make_history_df(days=38, start_price=200.0)
        res7 = compute_price_analysis(df, 7)
        res30 = compute_price_analysis(df, 30)

        self.assertEqual(len(res7["series_df"]), 8)
        self.assertEqual(len(res30["series_df"]), 31)
        expected_pct_7 = (
            (res7["current_price"] - res7["starting_price"]) / res7["starting_price"]
        ) * 100.0
        self.assertAlmostEqual(res7["percentage_change"], expected_pct_7, places=6)
        self.assertGreaterEqual(res30["highest_price"], res30["current_price"])
        self.assertLessEqual(res30["lowest_price"], res30["current_price"])

    def test_volatility_analysis_math_and_interpretation(self):
        # Exact known prices: 100 -> 110 (+10%), 110 -> 99 (-10%), 99 -> 108.9 (+10%)
        base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc).date()
        df = pd.DataFrame(
            [
                {"trade_date": base_dt + timedelta(days=0), "close_usd": 100.0, "volume_usd": 1000.0},
                {"trade_date": base_dt + timedelta(days=1), "close_usd": 110.0, "volume_usd": 1000.0},
                {"trade_date": base_dt + timedelta(days=2), "close_usd": 99.0, "volume_usd": 1000.0},
                {"trade_date": base_dt + timedelta(days=3), "close_usd": 108.9, "volume_usd": 1000.0},
            ]
        )
        res = compute_volatility_analysis(df, 7)
        # Sample std dev of [10, -10, 10]: mean = 10/3, var = ((20/3)^2 + (-40/3)^2 + (20/3)^2)/2 = 400/3
        expected_sd = math.sqrt(400.0 / 3.0)
        self.assertAlmostEqual(res["volatility_pct"], expected_sd, places=5)
        self.assertEqual(res["level"], "High Volatility")
        self.assertIn("larger fluctuations", res["explanation"])

    def test_volume_analysis_ratio_and_prev_7d_avg(self):
        df = _make_history_df(days=38, start_price=100.0, base_vol=2_000_000.0)
        res = compute_volume_analysis(df, 30)
        # Last day volume = 3_000_000, previous 7 days = 2_000_000 each
        self.assertAlmostEqual(res["current_volume"], 3_000_000.0, places=2)
        self.assertAlmostEqual(res["previous_7d_avg"], 2_000_000.0, places=2)
        self.assertAlmostEqual(res["vs_prev_7d_pct"], 50.0, places=2)
        expected_ratio = res["current_volume"] / res["average_volume"]
        self.assertAlmostEqual(res["volume_ratio"], expected_ratio, places=6)
        self.assertGreater(res["volume_ratio"], 1.4)

    def test_two_coin_normalized_comparison(self):
        df_a = _make_history_df(days=35, start_price=90000.0)
        df_b = _make_history_df(days=35, start_price=0.25)
        # Give Coin B an extra +20% jump on final day
        df_b.loc[df_b.index[-1], "close_usd"] = df_b["close_usd"].iloc[-1] * 1.25

        cmp_res = compute_coin_comparison(df_a, df_b, "BTC", "DOGE", 30)
        self.assertAlmostEqual(cmp_res["merged_df"]["pct_a"].iloc[0], 0.0, places=9)
        self.assertAlmostEqual(cmp_res["merged_df"]["pct_b"].iloc[0], 0.0, places=9)
        self.assertEqual(cmp_res["winner_symbol"], "DOGE")
        self.assertGreater(cmp_res["pct_change_b"], cmp_res["pct_change_a"])

    def test_coinbase_parser_and_db_persistence(self):
        base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc)
        raw = [
            [int((base_dt + timedelta(days=i)).timestamp()), 95.0, 105.0, 99.0, 100.0 + i, 500.0]
            for i in range(10)
        ]
        parsed = parse_coinbase_candles(raw, "BTC-USD", "BTC")
        self.assertEqual(len(parsed), 10)

        with tempfile.TemporaryDirectory() as tmpdir:
            repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "test.db")
            repo.init_schema()
            self.assertEqual(repo.upsert_candles(parsed), 10)
            self.assertEqual(repo.upsert_candles(parsed), 10)
            loaded = repo.get_coin_history("BTC-USD", limit_days=30)
            self.assertEqual(len(loaded), 10)
            self.assertTrue(loaded["trade_date"].is_monotonic_increasing)

        self.assertEqual(
            normalize_postgres_url("postgres://u:p@dpg-123.oregon-postgres.render.com/db"),
            "postgresql://u:p@dpg-123.oregon-postgres.render.com/db?sslmode=require",
        )

    def test_chart_and_html_builders(self):
        df = _make_history_df(days=38, start_price=100.0)
        price_res = compute_price_analysis(df, 30)
        volat_res = compute_volatility_analysis(df, 30)
        vol_res = compute_volume_analysis(df, 30)
        cmp_res = compute_coin_comparison(df, df, "BTC", "ETH", 30)

        self.assertEqual(len(build_price_chart(price_res["series_df"], "Bitcoin", True).data), 1)
        self.assertEqual(len(build_daily_returns_chart(volat_res["series_df"]).data), 1)
        self.assertEqual(len(build_fluctuation_chart(volat_res["series_df"]).data), 1)
        self.assertEqual(
            len(build_volume_chart(vol_res["series_df"], vol_res["average_volume"], vol_res["previous_7d_avg"]).data),
            3,
        )
        self.assertEqual(len(build_comparison_chart(cmp_res["merged_df"], "Bitcoin", "Ethereum").data), 2)

        html_cards = render_kpi_grid_html(
            [{"title": "Current Price", "value": "$100.00", "badge_text": "+1.00%", "badge_tone": "pos", "subtitle": "BTC"}]
        )
        self.assertIn("cl-kpi-card", html_cards)
        cmp_html = render_comparison_cards_html(
            {"label": "BTC", "start_price": "$100.00", "current_price": "$110.00", "pct_change": 10.0},
            {"label": "ETH", "start_price": "$50.00", "current_price": "$45.00", "pct_change": -10.0},
            30,
        )
        self.assertIn("cl-cmp-card", cmp_html)
        self.assertEqual(format_usd(0.345), "$0.3450")
        self.assertEqual(format_compact_usd(2_500_000_000), "$2.50B")

    def test_api_failure_handling_and_caching_prevents_duplicate_requests(self):
        fetch_market_overview.clear()
        fetch_coin_history.clear()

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
            }
        ]
        # Verify st.cache_data prevents repeated HTTP calls across repeated invocations
        with patch("src.market_api._HTTP.get", return_value=FakeResp(fake_market_payload)) as mock_get:
            first = fetch_market_overview()
            second = fetch_market_overview()
            self.assertEqual(first["coins"][0]["symbol"], "BTC")
            self.assertEqual(second["coins"][0]["current_price"], 85000.0)
            self.assertEqual(mock_get.call_count, 1)

        # Verify graceful MarketAPIError when all live APIs fail and no DB backup exists
        fetch_market_overview.clear()
        with patch("src.market_api._HTTP.get", side_effect=requests.Timeout("timeout")):
            with self.assertRaises(MarketAPIError):
                fetch_market_overview()

        fetch_coin_history.clear()
        with patch("src.market_api._HTTP.get", side_effect=requests.Timeout("timeout")):
            with patch("src.market_api.fetch_coinbase_daily_candles", side_effect=CoinbaseAPIError("down")):
                with patch("src.market_api._load_db_history_safely", return_value=None):
                    with self.assertRaises(MarketAPIError):
                        fetch_coin_history("bitcoin")

        fetch_market_overview.clear()
        fetch_coin_history.clear()


if __name__ == "__main__":
    unittest.main()
