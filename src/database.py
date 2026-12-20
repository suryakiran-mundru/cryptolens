"""Persistence layer supporting Render PostgreSQL (via DATABASE_URL) and local SQLite."""

from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.config import HISTORY_LOOKBACK_DAYS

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
    CREATE TABLE IF NOT EXISTS wishlist_items (
        client_id TEXT NOT NULL,
        coin_id TEXT NOT NULL,
        coin_symbol TEXT NOT NULL,
        coin_name TEXT NOT NULL,
        added_at TEXT NOT NULL,
        PRIMARY KEY (client_id, coin_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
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
    """Connection-reusing repository for historical candles and Wishlist persistence."""

    def __init__(
        self,
        database_url: str | None = None,
        sqlite_path: Path | str = DEFAULT_SQLITE_PATH,
    ) -> None:
        resolved_url = resolve_database_url(database_url)
        self.is_postgres = bool(resolved_url)
        self.postgres_url = normalize_postgres_url(resolved_url) if resolved_url else None
        self.sqlite_path = Path(sqlite_path)
        self.backend_label = "Render PostgreSQL" if self.is_postgres else "Local SQLite"
        self.ph = "%s" if self.is_postgres else "?"
        self._lock = threading.Lock()
        self._conn = None
        self._schema_ready = False

    def _open_connection(self):
        if self.is_postgres:
            try:
                import psycopg

                return psycopg.connect(self.postgres_url, connect_timeout=8)
            except Exception as exc:
                raise DatabaseError(
                    "Unable to connect to the configured PostgreSQL database."
                ) from exc
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.sqlite_path, check_same_thread=False)

    def _get_connection(self):
        """Reuse an open DB connection instead of reconnecting on every query."""
        if self._conn is None:
            self._conn = self._open_connection()
            return self._conn

        if self.is_postgres:
            if getattr(self._conn, "closed", False):
                self._conn = self._open_connection()
            else:
                try:
                    with self._conn.cursor() as cur:
                        cur.execute("SELECT 1")
                except Exception:
                    try:
                        self._conn.close()
                    except Exception:
                        pass
                    self._conn = self._open_connection()
        return self._conn

    @contextmanager
    def _session(self):
        with self._lock:
            conn = self._get_connection()
            yield conn

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except Exception:
                    pass
                self._conn = None

    def init_schema(self) -> None:
        """Create required tables once per repository lifecycle."""
        if self._schema_ready:
            return
        with self._session() as conn:
            cur = conn.cursor()
            for stmt in SCHEMA_STATEMENTS:
                cur.execute(stmt)
            conn.commit()
        self._schema_ready = True

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        self.init_schema()
        formatted = sql.replace("{p}", self.ph)
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(formatted, params)
            conn.commit()

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        self.init_schema()
        formatted = sql.replace("{p}", self.ph)
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(formatted, params)
            row = cur.fetchone()
            if row is None:
                return None
            cols = [desc[0] for desc in cur.description]
        return dict(zip(cols, row))

    def upsert_candles(self, records: list[dict[str, Any]]) -> int:
        """Insert or update historical daily candles idempotently."""
        if not records:
            return 0
        self.init_schema()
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
        self, product_id: str, limit_days: int = HISTORY_LOOKBACK_DAYS
    ) -> pd.DataFrame:
        """Return stored historical candles sorted chronologically by trade_date."""
        self.init_schema()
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
        self.init_schema()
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

    # --- Optimized Wishlist Operations (Duplicate-safe via PRIMARY KEY) ---

    def get_wishlist(self, client_id: str) -> list[dict[str, str]]:
        """Retrieve saved Wishlist entries for a client ordered by most recently added."""
        self.init_schema()
        sql = f"""
            SELECT coin_id, coin_symbol, coin_name, added_at
            FROM wishlist_items
            WHERE client_id = {self.ph}
            ORDER BY added_at DESC
        """
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(sql, (client_id,))
            rows = cur.fetchall()
        return [
            {
                "coin_id": r[0],
                "coin_symbol": r[1],
                "coin_name": r[2],
                "added_at": r[3],
            }
            for r in rows
        ]

    def add_wishlist_coin(
        self, client_id: str, coin_id: str, coin_symbol: str, coin_name: str
    ) -> None:
        """Idempotently add a coin to Wishlist (prevents duplicates via ON CONFLICT)."""
        self.init_schema()
        now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")
        sql = f"""
            INSERT INTO wishlist_items (client_id, coin_id, coin_symbol, coin_name, added_at)
            VALUES ({self.ph}, {self.ph}, {self.ph}, {self.ph}, {self.ph})
            ON CONFLICT (client_id, coin_id) DO UPDATE SET
                coin_symbol = EXCLUDED.coin_symbol,
                coin_name = EXCLUDED.coin_name
        """
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(sql, (client_id, coin_id, coin_symbol.upper(), coin_name, now_iso))
            conn.commit()

    def remove_wishlist_coin(self, client_id: str, coin_id: str) -> None:
        self.init_schema()
        sql = f"DELETE FROM wishlist_items WHERE client_id = {self.ph} AND coin_id = {self.ph}"
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(sql, (client_id, coin_id))
            conn.commit()

    def toggle_wishlist_coin(
        self, client_id: str, coin_id: str, coin_symbol: str, coin_name: str
    ) -> bool:
        """Toggle a coin in Wishlist; returns True if added, False if removed."""
        self.init_schema()
        check_sql = (
            f"SELECT 1 FROM wishlist_items WHERE client_id = {self.ph} AND coin_id = {self.ph}"
        )
        with self._session() as conn:
            cur = conn.cursor()
            cur.execute(check_sql, (client_id, coin_id))
            exists = cur.fetchone() is not None

        if exists:
            self.remove_wishlist_coin(client_id, coin_id)
            return False
        self.add_wishlist_coin(client_id, coin_id, coin_symbol, coin_name)
        return True


@st.cache_resource
def get_repository() -> MarketRepository:
    """Shared cached database repository resource across Streamlit reruns."""
    repo = MarketRepository()
    repo.init_schema()
    return repo
