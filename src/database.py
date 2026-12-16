"""Persistence layer supporting Render PostgreSQL (via DATABASE_URL) and local SQLite."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.coinbase_client import CoinbaseAPIError, fetch_coinbase_daily_candles
from src.config import COINS, FETCH_LOOKBACK_DAYS, STALE_DATA_HOURS

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent.parent / "data" / "cryptolens.db"

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS daily_market_data (
        product_id TEXT NOT NULL,
        coin_symbol TEXT NOT NULL,
        trade_date TEXT NOT NULL,
        open_usd DOUBLE PRECISION NOT NULL,
        high_usd DOUBLE PRECISION NOT NULL,
        low_usd DOUBLE PRECISION NOT NULL,
        close_usd DOUBLE PRECISION NOT NULL,
        volume_units DOUBLE PRECISION NOT NULL,
        source TEXT NOT NULL,
        fetched_at TEXT NOT NULL,
        PRIMARY KEY (product_id, trade_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT,
        role TEXT NOT NULL DEFAULT 'user',
        is_verified INTEGER NOT NULL DEFAULT 0,
        auth_provider TEXT NOT NULL DEFAULT 'local',
        totp_secret TEXT,
        two_factor_enabled INTEGER NOT NULL DEFAULT 0,
        verification_code TEXT,
        verification_expires_at TEXT,
        reset_code TEXT,
        reset_expires_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_sessions (
        session_token TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS portfolios (
        portfolio_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS portfolio_holdings (
        holding_id TEXT PRIMARY KEY,
        portfolio_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        coin_id TEXT NOT NULL,
        coin_symbol TEXT NOT NULL,
        coin_name TEXT NOT NULL,
        quantity DOUBLE PRECISION NOT NULL,
        buy_price_usd DOUBLE PRECISION NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        purchased_at TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS watchlist_items (
        user_id TEXT NOT NULL,
        coin_id TEXT NOT NULL,
        coin_symbol TEXT NOT NULL,
        coin_name TEXT NOT NULL,
        added_at TEXT NOT NULL,
        PRIMARY KEY (user_id, coin_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS price_alerts (
        alert_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        coin_id TEXT NOT NULL,
        coin_symbol TEXT NOT NULL,
        coin_name TEXT NOT NULL,
        condition TEXT NOT NULL,
        target_price_usd DOUBLE PRECISION NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 1,
        triggered_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS recently_viewed (
        user_id TEXT NOT NULL,
        coin_id TEXT NOT NULL,
        coin_symbol TEXT NOT NULL,
        coin_name TEXT NOT NULL,
        viewed_at TEXT NOT NULL,
        PRIMARY KEY (user_id, coin_id)
    )
    """,
]

UPSERT_CANDLES_SQL = """
INSERT INTO daily_market_data (
    product_id,
    coin_symbol,
    trade_date,
    open_usd,
    high_usd,
    low_usd,
    close_usd,
    volume_units,
    source,
    fetched_at
) VALUES ({placeholders})
ON CONFLICT (product_id, trade_date) DO UPDATE SET
    coin_symbol = EXCLUDED.coin_symbol,
    open_usd = EXCLUDED.open_usd,
    high_usd = EXCLUDED.high_usd,
    low_usd = EXCLUDED.low_usd,
    close_usd = EXCLUDED.close_usd,
    volume_units = EXCLUDED.volume_units,
    source = EXCLUDED.source,
    fetched_at = EXCLUDED.fetched_at
"""


class DatabaseError(RuntimeError):
    """Raised when database initialization or queries fail."""


def normalize_postgres_url(raw_url: str) -> str:
    """Normalize Render PostgreSQL connection string for psycopg."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if "render.com" in url and "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url


def resolve_secret(key: str, default: str | None = None) -> str | None:
    """Resolve configuration from environment variables or Streamlit secrets."""
    env_val = os.getenv(key)
    if env_val and env_val.strip():
        return env_val.strip()
    try:
        import streamlit as st

        if key in st.secrets:
            val = str(st.secrets[key]).strip()
            if val:
                return val
    except Exception:
        pass
    return default


def resolve_database_url(explicit_url: str | None = None) -> str | None:
    """Resolve DATABASE_URL from explicit argument, environment, or Streamlit secrets."""
    if explicit_url:
        return explicit_url.strip()
    return resolve_secret("DATABASE_URL")


class MarketRepository:
    """Repository abstracting Render PostgreSQL and local SQLite storage."""

    def __init__(
        self,
        database_url: str | None = None,
        sqlite_path: Path | str = DEFAULT_SQLITE_PATH,
    ) -> None:
        resolved_url = resolve_database_url(database_url)
        self.is_postgres = bool(resolved_url)
        self.postgres_url = normalize_postgres_url(resolved_url) if resolved_url else None
        self.sqlite_path = Path(sqlite_path)
        self.backend_label = (
            "Render PostgreSQL" if self.is_postgres else "Local SQLite (dev fallback)"
        )
        self.ph = "%s" if self.is_postgres else "?"

    def _connect(self):
        if self.is_postgres:
            try:
                import psycopg

                return psycopg.connect(self.postgres_url, connect_timeout=10)
            except Exception as exc:
                raise DatabaseError(
                    f"Unable to connect to Render PostgreSQL database: {exc}"
                ) from exc
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.sqlite_path)

    @contextmanager
    def _session(self):
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    def format_sql(self, sql: str) -> str:
        """Replace `{p}` placeholders with backend-specific parameter markers."""
        return sql.replace("{p}", self.ph)

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        formatted = self.format_sql(sql)
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(formatted, params)
            conn.commit()

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        formatted = self.format_sql(sql)
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(formatted, params)
            row = cur.fetchone()
            if row is None:
                return None
            cols = [desc[0] for desc in cur.description]
        return dict(zip(cols, row))

    def query_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        formatted = self.format_sql(sql)
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(formatted, params)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
        return [dict(zip(cols, row)) for row in rows]

    def init_schema(self) -> None:
        """Create all required CryptoLens tables if they do not exist."""
        with self._session() as conn:
            cur = conn.cursor()
            for stmt in SCHEMA_STATEMENTS:
                cur.execute(stmt)
            conn.commit()

    def upsert_candles(self, records: list[dict[str, Any]]) -> int:
        """Insert or update historical daily candles idempotently."""
        if not records:
            return 0
        placeholders = ", ".join([self.ph] * 10)
        sql = UPSERT_CANDLES_SQL.format(placeholders=placeholders)
        rows = [
            (
                r["product_id"],
                r["coin_symbol"],
                r["trade_date"],
                float(r["open_usd"]),
                float(r["high_usd"]),
                float(r["low_usd"]),
                float(r["close_usd"]),
                float(r["volume_units"]),
                r["source"],
                r["fetched_at"],
            )
            for r in records
        ]

        with self._session() as conn:
            cur = conn.cursor()
            cur.executemany(sql, rows)
            conn.commit()
        return len(rows)

    def get_coin_history(
        self, product_id: str, limit_days: int = FETCH_LOOKBACK_DAYS
    ) -> pd.DataFrame:
        """Return stored historical candles sorted chronologically by trade_date."""
        sql = f"""
            SELECT
                product_id,
                coin_symbol,
                trade_date,
                open_usd,
                high_usd,
                low_usd,
                close_usd,
                volume_units,
                source,
                fetched_at
            FROM daily_market_data
            WHERE product_id = {self.ph}
            ORDER BY trade_date DESC
            LIMIT {self.ph}
        """
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(sql, (product_id, limit_days))
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]

        if not rows:
            return pd.DataFrame(columns=cols)

        df = pd.DataFrame(rows, columns=cols)
        df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
        df = df.sort_values("trade_date", ascending=True).reset_index(drop=True)
        return df

    def get_sync_status(self, product_id: str) -> dict[str, Any]:
        """Return latest trade_date, fetched_at timestamp, and row count for a coin."""
        sql = f"""
            SELECT MAX(trade_date), MAX(fetched_at), COUNT(*)
            FROM daily_market_data
            WHERE product_id = {self.ph}
        """
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(sql, (product_id,))
            latest_date, latest_fetch, count = cur.fetchone()

        return {
            "latest_trade_date": latest_date,
            "last_fetched_at": latest_fetch,
            "row_count": int(count or 0),
        }

    def is_stale(self, product_id: str, max_age_hours: int = STALE_DATA_HOURS) -> bool:
        """Check whether stored data is missing, incomplete, or older than max_age_hours."""
        status = self.get_sync_status(product_id)
        if status["row_count"] < 95 or not status["last_fetched_at"]:
            return True
        try:
            fetched_dt = datetime.fromisoformat(str(status["last_fetched_at"])).replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            return True
        return datetime.now(timezone.utc) - fetched_dt > timedelta(hours=max_age_hours)

    def sync_all_coins(
        self, force: bool = False
    ) -> tuple[dict[str, dict[str, Any]], list[str]]:
        """Sync BTC, ETH, and SOL from Coinbase Exchange into the database."""
        self.init_schema()
        results: dict[str, dict[str, Any]] = {}
        warnings: list[str] = []

        for symbol, meta in COINS.items():
            product_id = meta["product_id"]
            needs_sync = force or self.is_stale(product_id)
            if needs_sync:
                try:
                    candles = fetch_coinbase_daily_candles(
                        product_id=product_id,
                        coin_symbol=symbol,
                        lookback_days=FETCH_LOOKBACK_DAYS,
                    )
                    upserted = self.upsert_candles(candles)
                    results[symbol] = {
                        "synced": True,
                        "rows_upserted": upserted,
                        "status": self.get_sync_status(product_id),
                    }
                except CoinbaseAPIError as exc:
                    existing_status = self.get_sync_status(product_id)
                    if existing_status["row_count"] > 0:
                        warnings.append(
                            f"{meta['name']} ({product_id}): Live refresh failed ({exc}). "
                            f"Showing stored {self.backend_label} data through "
                            f"{existing_status['latest_trade_date']}."
                        )
                        results[symbol] = {
                            "synced": False,
                            "rows_upserted": 0,
                            "status": existing_status,
                        }
                    else:
                        raise
            else:
                results[symbol] = {
                    "synced": False,
                    "rows_upserted": 0,
                    "status": self.get_sync_status(product_id),
                }

        return results, warnings
