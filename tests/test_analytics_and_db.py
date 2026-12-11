"""Unit tests for CryptoLens Coinbase parser, database persistence, and analytics."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.analytics import (
    build_comparison_dataframe,
    format_units,
    inspect_date_row,
    prepare_period_dataframe,
    summarize_coin_metrics,
)
from src.coinbase_client import CoinbaseAPIError, parse_coinbase_candles
from src.config import COINS
from src.database import MarketRepository, normalize_postgres_url
from src.ui_charts import (
    build_comparison_figure,
    build_price_ma_figure,
    build_volume_figure,
    format_sync_timestamp,
    render_kpi_card_html,
)


class CryptoLensTests(unittest.TestCase):
    def _make_raw_candles(self, days: int = 35, start_price: float = 100.0):
        base_dt = datetime(2026, 10, 1, tzinfo=timezone.utc)
        rows = []
        for i in range(days):
            ts = int((base_dt + timedelta(days=i)).timestamp())
            close_p = start_price + i * 2.0
            open_p = close_p - 1.0
            low_p = open_p - 1.5
            high_p = close_p + 1.5
            vol = 1000.0 + i * 10.0
            rows.append([ts, low_p, high_p, open_p, close_p, vol])
        return rows

    def test_parse_coinbase_candles_sorts_and_deduplicates(self):
        raw = self._make_raw_candles(days=5)
        # Reverse order + duplicate day with updated close
        raw_shuffled = list(reversed(raw))
        raw_shuffled.append([raw[0][0], 95.0, 105.0, 98.0, 101.0, 1234.0])

        parsed = parse_coinbase_candles(raw_shuffled, product_id="BTC-USD", coin_symbol="BTC")
        self.assertEqual(len(parsed), 5)
        self.assertEqual(parsed[0]["trade_date"], "2026-10-01")
        self.assertEqual(parsed[-1]["trade_date"], "2026-10-05")
        self.assertEqual(parsed[0]["source"], "Coinbase Exchange")

    def test_parse_coinbase_candles_rejects_empty(self):
        with self.assertRaises(CoinbaseAPIError):
            parse_coinbase_candles([], product_id="BTC-USD", coin_symbol="BTC")

    def test_sqlite_upsert_is_idempotent_and_reads_chronologically(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            repo = MarketRepository(database_url=None, sqlite_path=db_path)
            repo.init_schema()

            candles = parse_coinbase_candles(
                self._make_raw_candles(days=15, start_price=50.0),
                product_id="SOL-USD",
                coin_symbol="SOL",
            )
            count1 = repo.upsert_candles(candles)
            count2 = repo.upsert_candles(candles)
            self.assertEqual(count1, 15)
            self.assertEqual(count2, 15)

            status = repo.get_sync_status("SOL-USD")
            self.assertEqual(status["row_count"], 15)

            df = repo.get_coin_history("SOL-USD", limit_days=30)
            self.assertEqual(len(df), 15)
            self.assertTrue(df["trade_date"].is_monotonic_increasing)

    def test_7_day_moving_average_and_period_metrics(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "test.db")
            repo.init_schema()
            candles = parse_coinbase_candles(
                self._make_raw_candles(days=40, start_price=100.0),
                product_id="BTC-USD",
                coin_symbol="BTC",
            )
            repo.upsert_candles(candles)
            df = repo.get_coin_history("BTC-USD", limit_days=110)

            win_7 = prepare_period_dataframe(df, period_days=7)
            # Last 7 days elapsed -> 8 rows (t-7 through t)
            self.assertEqual(len(win_7), 8)
            # Day 0 in 7-day window already has full 7-day MA because lookback was included
            expected_ma_last = sum(win_7["close_usd"].tail(7)) / 7.0
            self.assertAlmostEqual(win_7["ma_7d"].iloc[-1], expected_ma_last, places=6)

            summary = summarize_coin_metrics(win_7, "BTC")
            self.assertEqual(summary["coin_symbol"], "BTC")
            self.assertGreater(summary["period_change_pct"], 0)
            self.assertIn("BTC", format_units(summary["latest_volume_units"], "BTC"))

            # Inspect individual date
            row = inspect_date_row(win_7, win_7["trade_date"].iloc[-1])
            self.assertIsNotNone(row)
            self.assertEqual(row["close_usd"], summary["latest_close_usd"])

    def test_two_coin_comparison_starts_at_zero(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "test.db")
            repo.init_schema()
            btc = parse_coinbase_candles(
                self._make_raw_candles(days=20, start_price=50000.0),
                product_id="BTC-USD",
                coin_symbol="BTC",
            )
            sol = parse_coinbase_candles(
                self._make_raw_candles(days=20, start_price=100.0),
                product_id="SOL-USD",
                coin_symbol="SOL",
            )
            repo.upsert_candles(btc)
            repo.upsert_candles(sol)

            df_btc = repo.get_coin_history("BTC-USD", limit_days=110)
            df_sol = repo.get_coin_history("SOL-USD", limit_days=110)

            merged, summary = build_comparison_dataframe(df_btc, df_sol, "BTC", "SOL", 7)
            self.assertAlmostEqual(merged["pct_a"].iloc[0], 0.0, places=9)
            self.assertAlmostEqual(merged["pct_b"].iloc[0], 0.0, places=9)
            self.assertEqual(summary["start_date"], merged["trade_date"].iloc[0])

    def test_normalize_postgres_url(self):
        self.assertEqual(
            normalize_postgres_url("postgres://user:pass@dpg-123.oregon-postgres.render.com/db"),
            "postgresql://user:pass@dpg-123.oregon-postgres.render.com/db?sslmode=require",
        )

    def test_ui_chart_and_kpi_helpers(self):
        self.assertEqual(
            format_sync_timestamp("2026-12-11T17:18:04"),
            "Dec 11, 2026 · 17:18 UTC",
        )
        card_html = render_kpi_card_html(
            title="7-Day Moving Average",
            value="$46,888.67",
            badge_text="▼ Close -0.19% (Below 7D MA)",
            badge_tone="neg",
            subtitle="Smoothed 7-day average",
        )
        self.assertIn("cl-badge-neg", card_html)
        self.assertIn("$46,888.67", card_html)

        with tempfile.TemporaryDirectory() as tmpdir:
            repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "test.db")
            repo.init_schema()
            btc = parse_coinbase_candles(
                self._make_raw_candles(days=20, start_price=50000.0),
                product_id="BTC-USD",
                coin_symbol="BTC",
            )
            eth = parse_coinbase_candles(
                self._make_raw_candles(days=20, start_price=2500.0),
                product_id="ETH-USD",
                coin_symbol="ETH",
            )
            repo.upsert_candles(btc)
            repo.upsert_candles(eth)

            win_btc = prepare_period_dataframe(repo.get_coin_history("BTC-USD"), 7)
            fig_price = build_price_ma_figure(win_btc, COINS["BTC"])
            self.assertEqual(len(fig_price.data), 2)

            fig_vol = build_volume_figure(win_btc, "BTC", float(win_btc["volume_units"].mean()))
            self.assertEqual(len(fig_vol.data), 2)
            # No overlapping inline annotations on volume chart
            self.assertEqual(len(fig_vol.layout.annotations), 0)

            merged, _ = build_comparison_dataframe(
                repo.get_coin_history("BTC-USD"),
                repo.get_coin_history("ETH-USD"),
                "BTC",
                "ETH",
                7,
            )
            fig_cmp = build_comparison_figure(merged, COINS["BTC"], COINS["ETH"])
            self.assertEqual(len(fig_cmp.data), 2)


if __name__ == "__main__":
    unittest.main()
