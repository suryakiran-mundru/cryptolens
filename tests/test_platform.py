"""Unit tests for Auth (bcrypt, 2FA, sessions, RBAC), Portfolio, Alerts, and Reports."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pyotp

from src.auth import (
    AuthError,
    authenticate_user,
    complete_password_reset,
    create_remember_session,
    enable_totp,
    initiate_password_reset,
    list_all_users,
    register_user,
    resolve_remember_session,
    revoke_remember_session,
    setup_totp_secret,
    update_user_role,
    verify_password,
    verify_totp_code,
    verify_user_email,
)
from src.database import MarketRepository
from src.portfolio import (
    add_holding,
    create_portfolio,
    create_price_alert,
    evaluate_holdings,
    evaluate_user_alerts,
    generate_portfolio_csv,
    generate_portfolio_pdf,
    list_user_portfolios,
    toggle_watchlist,
)


class PlatformTests(unittest.TestCase):
    def _make_repo(self, tmpdir: str) -> MarketRepository:
        repo = MarketRepository(database_url=None, sqlite_path=Path(tmpdir) / "platform.db")
        repo.init_schema()
        return repo

    def test_register_verify_login_2fa_and_reset(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = self._make_repo(tmpdir)
            reg = register_user(
                repo,
                username="alice_dev",
                full_name="Alice Dev",
                email="Alice@Example.com",
                password="StrongPassword1!",
                confirm_password="StrongPassword1!",
            )
            user = reg["user"]
            self.assertEqual(user["email"], "alice@example.com")
            self.assertFalse(user["is_verified"])
            self.assertEqual(user["role"], "user")
            self.assertIsNotNone(reg["dev_verification_code"])

            # Verify stored password is bcrypt hashed (not plaintext)
            raw_row = repo.query_one(
                "SELECT password_hash FROM users WHERE user_id = {p}", (user["user_id"],)
            )
            self.assertTrue(raw_row["password_hash"].startswith("$2"))
            self.assertTrue(verify_password("StrongPassword1!", raw_row["password_hash"]))

            # Verify email
            verify_user_email(repo, "alice@example.com", reg["dev_verification_code"])
            auth_res = authenticate_user(repo, "alice_dev", "StrongPassword1!")
            self.assertFalse(auth_res["requires_2fa"])
            self.assertTrue(auth_res["user"]["is_verified"])

            # Enable TOTP 2FA
            setup = setup_totp_secret(repo, user["user_id"], user["email"])
            totp = pyotp.TOTP(setup["secret"])
            enable_totp(repo, user["user_id"], totp.now())
            auth_2fa = authenticate_user(repo, "alice@example.com", "StrongPassword1!")
            self.assertTrue(auth_2fa["requires_2fa"])
            self.assertTrue(verify_totp_code(auth_2fa["totp_secret"], totp.now()))

            # Remember me session
            tok = create_remember_session(repo, user["user_id"])
            resolved = resolve_remember_session(repo, tok)
            self.assertEqual(resolved["user_id"], user["user_id"])
            revoke_remember_session(repo, tok)
            self.assertIsNone(resolve_remember_session(repo, tok))

            # Forgot / Reset password
            rst = initiate_password_reset(repo, "alice@example.com")
            complete_password_reset(
                repo,
                "alice@example.com",
                rst["dev_reset_code"],
                "NewStrongPass2@",
                "NewStrongPass2@",
            )
            with self.assertRaises(AuthError):
                authenticate_user(repo, "alice@example.com", "StrongPassword1!")
            self.assertTrue(
                authenticate_user(repo, "alice@example.com", "NewStrongPass2@")["user"]["user_id"]
                == user["user_id"]
            )

            # Admin role update
            update_user_role(repo, user["user_id"], "admin")
            all_u = list_all_users(repo)
            self.assertEqual(all_u[0]["role"], "admin")

    def test_portfolio_pnl_watchlist_alerts_and_reports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = self._make_repo(tmpdir)
            reg = register_user(
                repo,
                username="bob_trader",
                full_name="Bob Trader",
                email="bob@example.com",
                password="StrongPassword1!",
                confirm_password="StrongPassword1!",
            )
            uid = reg["user"]["user_id"]
            portfolios = list_user_portfolios(repo, uid)
            self.assertEqual(len(portfolios), 1)
            pid2 = create_portfolio(repo, uid, "Altcoin Bag", "High conviction")
            self.assertEqual(len(list_user_portfolios(repo, uid)), 2)

            add_holding(
                repo,
                uid,
                pid2,
                "bitcoin",
                "BTC",
                "Bitcoin",
                0.5,
                60000.0,
                "2026-11-01",
                "Core position",
            )
            add_holding(
                repo,
                uid,
                pid2,
                "solana",
                "SOL",
                "Solana",
                10.0,
                150.0,
                "2026-11-10",
                "",
            )

            from src.portfolio import list_holdings

            holdings = list_holdings(repo, uid, pid2)
            live_map = {
                "bitcoin": {"current_price": 80000.0, "price_change_percentage_24h_in_currency": 2.0},
                "solana": {"current_price": 200.0, "price_change_percentage_24h_in_currency": -5.0},
            }
            eval_df, summary = evaluate_holdings(holdings, live_map)
            # Invested: 30000 + 1500 = 31500; Value: 40000 + 2000 = 42000; P&L: +10500 (+33.33%)
            self.assertAlmostEqual(summary["total_invested_usd"], 31500.0, places=2)
            self.assertAlmostEqual(summary["current_value_usd"], 42000.0, places=2)
            self.assertAlmostEqual(summary["total_pnl_usd"], 10500.0, places=2)
            self.assertEqual(summary["unique_coins"], 2)

            # Watchlist toggle
            self.assertTrue(toggle_watchlist(repo, uid, "bitcoin", "BTC", "Bitcoin"))
            self.assertFalse(toggle_watchlist(repo, uid, "bitcoin", "BTC", "Bitcoin"))

            # Price alert trigger
            create_price_alert(repo, uid, "bitcoin", "BTC", "Bitcoin", "above", 75000.0)
            triggered = evaluate_user_alerts(repo, uid, live_map)
            self.assertEqual(len(triggered), 1)
            self.assertEqual(triggered[0]["coin_symbol"], "BTC")
            # Does not re-trigger once marked inactive
            self.assertEqual(len(evaluate_user_alerts(repo, uid, live_map)), 0)

            # Reports (CSV & PDF)
            csv_bytes = generate_portfolio_csv(eval_df)
            self.assertIn(b"BTC", csv_bytes)
            pdf_bytes = generate_portfolio_pdf("Bob Trader", "Altcoin Bag", summary, eval_df)
            self.assertTrue(pdf_bytes.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
