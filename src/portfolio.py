"""Portfolio management, Watchlist, Price Alerts, Recently Viewed, and CSV/PDF reports."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from src.database import MarketRepository


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


# --- Portfolios & Holdings ---

def list_user_portfolios(repo: MarketRepository, user_id: str) -> list[dict[str, Any]]:
    return repo.query_all(
        "SELECT * FROM portfolios WHERE user_id = {p} ORDER BY created_at ASC",
        (user_id,),
    )


def create_portfolio(
    repo: MarketRepository, user_id: str, name: str, description: str = ""
) -> str:
    clean_name = name.strip()
    if len(clean_name) < 2:
        raise ValueError("Portfolio name must be at least 2 characters.")
    pid = str(uuid.uuid4())
    repo.execute(
        """
        INSERT INTO portfolios (portfolio_id, user_id, name, description, created_at)
        VALUES ({p}, {p}, {p}, {p}, {p})
        """,
        (pid, user_id, clean_name, description.strip(), _now_iso()),
    )
    return pid


def delete_portfolio(repo: MarketRepository, user_id: str, portfolio_id: str) -> None:
    repo.execute(
        "DELETE FROM portfolio_holdings WHERE portfolio_id = {p} AND user_id = {p}",
        (portfolio_id, user_id),
    )
    repo.execute(
        "DELETE FROM portfolios WHERE portfolio_id = {p} AND user_id = {p}",
        (portfolio_id, user_id),
    )


def list_holdings(
    repo: MarketRepository, user_id: str, portfolio_id: str | None = None
) -> list[dict[str, Any]]:
    if portfolio_id:
        return repo.query_all(
            """
            SELECT * FROM portfolio_holdings
            WHERE user_id = {p} AND portfolio_id = {p}
            ORDER BY created_at DESC
            """,
            (user_id, portfolio_id),
        )
    return repo.query_all(
        """
        SELECT * FROM portfolio_holdings
        WHERE user_id = {p}
        ORDER BY created_at DESC
        """,
        (user_id,),
    )


def add_holding(
    repo: MarketRepository,
    user_id: str,
    portfolio_id: str,
    coin_id: str,
    coin_symbol: str,
    coin_name: str,
    quantity: float,
    buy_price_usd: float,
    purchased_at: str,
    notes: str = "",
) -> str:
    if quantity <= 0:
        raise ValueError("Quantity must be greater than 0.")
    if buy_price_usd <= 0:
        raise ValueError("Buy price must be greater than 0.")

    hid = str(uuid.uuid4())
    repo.execute(
        """
        INSERT INTO portfolio_holdings (
            holding_id, portfolio_id, user_id, coin_id, coin_symbol, coin_name,
            quantity, buy_price_usd, notes, purchased_at, created_at
        ) VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
        """,
        (
            hid,
            portfolio_id,
            user_id,
            coin_id,
            coin_symbol.upper(),
            coin_name,
            float(quantity),
            float(buy_price_usd),
            notes.strip(),
            purchased_at,
            _now_iso(),
        ),
    )
    return hid


def delete_holding(repo: MarketRepository, user_id: str, holding_id: str) -> None:
    repo.execute(
        "DELETE FROM portfolio_holdings WHERE holding_id = {p} AND user_id = {p}",
        (holding_id, user_id),
    )


def evaluate_holdings(
    holdings: list[dict[str, Any]], live_prices_by_id: dict[str, dict[str, Any]]
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Calculate live portfolio value, invested amount, total P&L, and today's P&L."""
    if not holdings:
        empty_df = pd.DataFrame(
            columns=[
                "holding_id",
                "portfolio_id",
                "coin_id",
                "coin_symbol",
                "coin_name",
                "quantity",
                "buy_price_usd",
                "current_price_usd",
                "invested_usd",
                "current_value_usd",
                "pnl_usd",
                "pnl_pct",
                "daily_pnl_usd",
                "purchased_at",
                "notes",
            ]
        )
        return empty_df, {
            "total_invested_usd": 0.0,
            "current_value_usd": 0.0,
            "total_pnl_usd": 0.0,
            "daily_pnl_usd": 0.0,
            "overall_return_pct": 0.0,
            "unique_coins": 0,
        }

    rows = []
    for h in holdings:
        cid = h["coin_id"]
        live = live_prices_by_id.get(cid, {})
        cur_price = float(live.get("current_price") or h["buy_price_usd"])
        chg_24h = float(live.get("price_change_percentage_24h_in_currency") or live.get("price_change_percentage_24h") or 0.0)

        qty = float(h["quantity"])
        buy_p = float(h["buy_price_usd"])
        invested = qty * buy_p
        value = qty * cur_price
        pnl = value - invested
        pnl_pct = (pnl / invested * 100.0) if invested > 0 else 0.0

        # Daily P&L derived from 24h percentage change: prev_val = value / (1 + chg_24h/100)
        denom = 1.0 + (chg_24h / 100.0)
        prev_value = (value / denom) if denom > 0 else value
        daily_pnl = value - prev_value

        rows.append(
            {
                "holding_id": h["holding_id"],
                "portfolio_id": h["portfolio_id"],
                "coin_id": cid,
                "coin_symbol": h["coin_symbol"],
                "coin_name": h["coin_name"],
                "quantity": qty,
                "buy_price_usd": buy_p,
                "current_price_usd": cur_price,
                "invested_usd": invested,
                "current_value_usd": value,
                "pnl_usd": pnl,
                "pnl_pct": pnl_pct,
                "daily_pnl_usd": daily_pnl,
                "purchased_at": h["purchased_at"],
                "notes": h.get("notes", ""),
            }
        )

    df = pd.DataFrame(rows)
    total_invested = float(df["invested_usd"].sum())
    current_value = float(df["current_value_usd"].sum())
    total_pnl = current_value - total_invested
    daily_pnl = float(df["daily_pnl_usd"].sum())
    overall_return_pct = (total_pnl / total_invested * 100.0) if total_invested > 0 else 0.0

    summary = {
        "total_invested_usd": total_invested,
        "current_value_usd": current_value,
        "total_pnl_usd": total_pnl,
        "daily_pnl_usd": daily_pnl,
        "overall_return_pct": overall_return_pct,
        "unique_coins": int(df["coin_id"].nunique()),
    }
    return df, summary


# --- Watchlist ---

def list_watchlist(repo: MarketRepository, user_id: str) -> list[dict[str, Any]]:
    return repo.query_all(
        "SELECT * FROM watchlist_items WHERE user_id = {p} ORDER BY added_at DESC",
        (user_id,),
    )


def get_watchlist_ids(repo: MarketRepository, user_id: str) -> set[str]:
    rows = repo.query_all(
        "SELECT coin_id FROM watchlist_items WHERE user_id = {p}",
        (user_id,),
    )
    return {r["coin_id"] for r in rows}


def toggle_watchlist(
    repo: MarketRepository,
    user_id: str,
    coin_id: str,
    coin_symbol: str,
    coin_name: str,
) -> bool:
    """Toggle coin in user's watchlist; returns True if now watched, False if removed."""
    existing = repo.query_one(
        "SELECT coin_id FROM watchlist_items WHERE user_id = {p} AND coin_id = {p}",
        (user_id, coin_id),
    )
    if existing:
        repo.execute(
            "DELETE FROM watchlist_items WHERE user_id = {p} AND coin_id = {p}",
            (user_id, coin_id),
        )
        return False

    repo.execute(
        """
        INSERT INTO watchlist_items (user_id, coin_id, coin_symbol, coin_name, added_at)
        VALUES ({p}, {p}, {p}, {p}, {p})
        """,
        (user_id, coin_id, coin_symbol.upper(), coin_name, _now_iso()),
    )
    return True


# --- Price Alerts ---

def list_alerts(repo: MarketRepository, user_id: str) -> list[dict[str, Any]]:
    return repo.query_all(
        "SELECT * FROM price_alerts WHERE user_id = {p} ORDER BY created_at DESC",
        (user_id,),
    )


def create_price_alert(
    repo: MarketRepository,
    user_id: str,
    coin_id: str,
    coin_symbol: str,
    coin_name: str,
    condition: str,
    target_price_usd: float,
) -> str:
    if condition not in {"above", "below"}:
        raise ValueError("Condition must be 'above' or 'below'.")
    if target_price_usd <= 0:
        raise ValueError("Target price must be greater than 0.")
    aid = str(uuid.uuid4())
    repo.execute(
        """
        INSERT INTO price_alerts (
            alert_id, user_id, coin_id, coin_symbol, coin_name,
            condition, target_price_usd, is_active, created_at
        ) VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, 1, {p})
        """,
        (
            aid,
            user_id,
            coin_id,
            coin_symbol.upper(),
            coin_name,
            condition,
            float(target_price_usd),
            _now_iso(),
        ),
    )
    return aid


def delete_alert(repo: MarketRepository, user_id: str, alert_id: str) -> None:
    repo.execute(
        "DELETE FROM price_alerts WHERE alert_id = {p} AND user_id = {p}",
        (alert_id, user_id),
    )


def evaluate_user_alerts(
    repo: MarketRepository, user_id: str, live_prices_by_id: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Check active alerts against live prices and mark newly triggered alerts."""
    alerts = list_alerts(repo, user_id)
    triggered: list[dict[str, Any]] = []
    now = _now_iso()
    for a in alerts:
        if int(a["is_active"] or 0) != 1:
            continue
        live = live_prices_by_id.get(a["coin_id"])
        if not live:
            continue
        price = float(live.get("current_price") or 0)
        target = float(a["target_price_usd"])
        hit = (a["condition"] == "above" and price >= target) or (
            a["condition"] == "below" and price <= target
        )
        if hit:
            repo.execute(
                "UPDATE price_alerts SET is_active = 0, triggered_at = {p} WHERE alert_id = {p}",
                (now, a["alert_id"]),
            )
            item = dict(a)
            item["triggered_price_usd"] = price
            item["triggered_at"] = now
            triggered.append(item)
    return triggered


# --- Recently Viewed ---

def record_recently_viewed(
    repo: MarketRepository, user_id: str, coin_id: str, coin_symbol: str, coin_name: str
) -> None:
    now = _now_iso()
    repo.execute(
        """
        INSERT INTO recently_viewed (user_id, coin_id, coin_symbol, coin_name, viewed_at)
        VALUES ({p}, {p}, {p}, {p}, {p})
        ON CONFLICT (user_id, coin_id) DO UPDATE SET
            coin_symbol = EXCLUDED.coin_symbol,
            coin_name = EXCLUDED.coin_name,
            viewed_at = EXCLUDED.viewed_at
        """,
        (user_id, coin_id, coin_symbol.upper(), coin_name, now),
    )


def list_recently_viewed(
    repo: MarketRepository, user_id: str, limit: int = 6
) -> list[dict[str, Any]]:
    return repo.query_all(
        """
        SELECT * FROM recently_viewed
        WHERE user_id = {p}
        ORDER BY viewed_at DESC
        LIMIT {p}
        """,
        (user_id, limit),
    )


# --- Reports (CSV & PDF) ---

def generate_portfolio_csv(eval_df: pd.DataFrame) -> bytes:
    """Export evaluated portfolio holdings to UTF-8 CSV bytes."""
    export_cols = [
        "coin_name",
        "coin_symbol",
        "quantity",
        "buy_price_usd",
        "current_price_usd",
        "invested_usd",
        "current_value_usd",
        "pnl_usd",
        "pnl_pct",
        "daily_pnl_usd",
        "purchased_at",
        "notes",
    ]
    available = [c for c in export_cols if c in eval_df.columns]
    return eval_df[available].to_csv(index=False).encode("utf-8")


def generate_portfolio_pdf(
    user_name: str,
    portfolio_name: str,
    summary: dict[str, Any],
    eval_df: pd.DataFrame,
) -> bytes:
    """Generate a clean PDF portfolio investment report using fpdf2."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "CryptoLens - Portfolio Investment Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        f"Investor: {user_name}  |  Portfolio: {portfolio_name}  |  Generated: {_now_iso()} UTC",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Total Invested: ${summary['total_invested_usd']:,.2f}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 6, f"Current Value: ${summary['current_value_usd']:,.2f}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(
        0,
        6,
        f"Total P&L: ${summary['total_pnl_usd']:+,.2f} ({summary['overall_return_pct']:+.2f}%)",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.cell(0, 6, f"Today's Est. P&L: ${summary['daily_pnl_usd']:+,.2f}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 6, f"Assets Held: {summary['unique_coins']}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Holdings Breakdown", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    headers = ["Coin", "Qty", "Buy USD", "Live USD", "Value USD", "P&L USD", "P&L %"]
    widths = [32, 24, 26, 26, 28, 28, 22]
    pdf.set_font("Helvetica", "B", 9)
    for h, w in zip(headers, widths):
        pdf.cell(w, 7, h, border=1)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    for _, row in eval_df.iterrows():
        vals = [
            f"{row['coin_symbol']}",
            f"{row['quantity']:.4g}",
            f"${row['buy_price_usd']:,.2f}",
            f"${row['current_price_usd']:,.2f}",
            f"${row['current_value_usd']:,.2f}",
            f"${row['pnl_usd']:+,.2f}",
            f"{row['pnl_pct']:+.2f}%",
        ]
        for v, w in zip(vals, widths):
            pdf.cell(w, 7, v[:14], border=1)
        pdf.ln()

    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(
        0,
        5,
        "Disclaimer: CryptoLens is for market observation and portfolio tracking only. "
        "This report is not financial or investment advice.",
    )
    return bytes(pdf.output())
