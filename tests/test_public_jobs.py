from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bist_ai_radar import public_jobs
from bist_ai_radar.db import connect, init_db
from bist_ai_radar.models import CompanyProfile
from bist_ai_radar.repositories import MarketRepository


class PublicJobsTests(unittest.TestCase):
    def test_public_runner_does_not_import_training_or_private_bot(self) -> None:
        for module in ("bist_ai_radar.scheduler", "bist_ai_radar.ml", "bist_ai_radar.bot"):
            self.assertNotIn(module, sys.modules)

    def test_empty_universe_does_not_fetch_financials(self) -> None:
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"DATABASE_URL": f"sqlite:///{Path(directory) / 'test.sqlite3'}"}), patch(
            "bist_ai_radar.public_jobs.KapFinancialFeed"
        ) as feed:
            result = public_jobs.financial_universe_scan(batch_size=1)
            self.assertEqual(result.requested, 0)
            feed.assert_not_called()

    def test_empty_financial_result_records_status(self) -> None:
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"DATABASE_URL": f"sqlite:///{Path(directory) / 'test.sqlite3'}"}), patch(
            "bist_ai_radar.public_jobs.KapFinancialFeed"
        ) as feed, patch("bist_ai_radar.public_jobs.time.sleep"):
            init_db()
            with connect() as connection:
                MarketRepository(connection).upsert_companies([CompanyProfile("TEST", "Example", "", "", "BILISIM")])
            feed.return_value.read_snapshots.return_value = []
            result = public_jobs.financial_universe_scan(batch_size=1, time_budget_seconds=10)
            self.assertEqual(result.empty, 1)
            with connect() as connection:
                row = connection.execute("SELECT state_value FROM sync_state WHERE state_key = ?", ("financial_universe_status:TEST",)).fetchone()
                self.assertEqual(row["state_value"], "EMPTY")

    def test_unknown_command_does_not_start_a_job(self) -> None:
        with patch.object(sys, "argv", ["public_jobs", "train-model"]):
            with self.assertRaisesRegex(SystemExit, "Use public-cloud-refresh"):
                public_jobs.main()

    def test_benchmark_is_stored_under_its_own_symbol(self) -> None:
        from datetime import date
        from unittest.mock import MagicMock
        from bist_ai_radar.models import PriceBar
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"DATABASE_URL": f"sqlite:///{Path(directory) / 'test.sqlite3'}"}):
            init_db()
            feed = MagicMock()
            feed.read_price_bars.return_value = [
                PriceBar("XU100.IS", date(2026, 11, 26), 1, 1, 1, 1, 0),
                PriceBar("XU100.IS", date(2026, 11, 28), 1, 1, 1, 1, 0),
            ]
            self.assertTrue(public_jobs.refresh_benchmark(feed, date(2026, 11, 27)))
            feed.read_price_bars.assert_called_once_with("XU100.IS", days=400)
            with connect() as connection:
                rows = connection.execute("SELECT symbol, day FROM price_bars").fetchall()
            self.assertEqual([(row["symbol"], row["day"]) for row in rows], [("XU100", "2026-11-26")])
            feed.read_price_bars.side_effect = RuntimeError("offline")
            self.assertFalse(public_jobs.refresh_benchmark(feed, date(2026, 11, 27)))


    def test_unlisted_symbols_do_not_stop_the_price_refresh(self) -> None:
        from datetime import date

        from bist_ai_radar.models import PriceBar

        completed = date(2026, 12, 9)
        dead = [f"DEAD{index}" for index in range(12)]

        def read_price_bars(symbol, days):
            if symbol.startswith("DEAD"):
                raise RuntimeError(f"Yahoo Finance price fetch failed for {symbol}: No Yahoo Finance data for {symbol}.IS: None")
            return [PriceBar(symbol, completed, 10, 11, 9, 10, 1000, raw_close=10)]

        with TemporaryDirectory() as directory, patch.dict(os.environ, {"DATABASE_URL": f"sqlite:///{Path(directory) / 'test.sqlite3'}"}), patch(
            "bist_ai_radar.public_jobs.KapUniverseFeed"
        ) as universe, patch("bist_ai_radar.public_jobs.YahooFinanceFeed") as feed, patch(
            "bist_ai_radar.public_jobs.last_completed_session", return_value=completed
        ), patch("bist_ai_radar.public_jobs.publish_public_snapshot"), patch(
            "bist_ai_radar.public_jobs.financial_universe_scan"
        ), patch("bist_ai_radar.public_jobs.time.sleep"):
            universe.return_value.read_companies.return_value = [
                CompanyProfile(symbol, symbol, "", "", "BILISIM") for symbol in [*dead, "LIVE"]
            ]
            feed.return_value.read_price_bars.side_effect = read_price_bars
            public_jobs.public_close_refresh(price_budget_seconds=60)
            with connect() as connection:
                row = connection.execute("SELECT MAX(day) AS day FROM price_bars WHERE symbol = 'LIVE'").fetchone()
            self.assertEqual(row["day"], completed.isoformat())

    def test_late_refresh_keeps_newer_prices_when_the_last_session_is_missing(self) -> None:
        from datetime import date

        from bist_ai_radar.models import PriceBar

        stored, previous, completed = date(2026, 12, 18), date(2026, 12, 21), date(2026, 12, 22)

        def bar(symbol, day):
            return PriceBar(symbol, day, 10, 11, 9, 10, 1000, raw_close=10)

        published = {"FULL": [previous, completed], "LATE": [stored, previous], "SAME": [stored]}
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"DATABASE_URL": f"sqlite:///{Path(directory) / 'test.sqlite3'}"}), patch(
            "bist_ai_radar.public_jobs.KapUniverseFeed"
        ) as universe, patch("bist_ai_radar.public_jobs.YahooFinanceFeed") as feed, patch(
            "bist_ai_radar.public_jobs.last_completed_session", return_value=completed
        ), patch("bist_ai_radar.public_jobs.publish_public_snapshot"), patch(
            "bist_ai_radar.public_jobs.financial_universe_scan"
        ), patch("bist_ai_radar.public_jobs.time.sleep"), patch("builtins.print") as output:
            init_db()
            with connect() as connection:
                MarketRepository(connection).upsert_price_bars([bar(symbol, stored) for symbol in published])
            universe.return_value.read_companies.return_value = [
                CompanyProfile(symbol, symbol, "", "", "BILISIM") for symbol in published
            ]
            feed.return_value.read_price_bars.side_effect = lambda symbol, days: [
                bar(symbol, day) for day in published.get(symbol, [completed])
            ]
            public_jobs.public_close_refresh(price_budget_seconds=60)
            with connect() as connection:
                latest = {
                    row["symbol"]: row["day"] for row in connection.execute(
                        "SELECT symbol, MAX(day) AS day FROM price_bars GROUP BY symbol"
                    ).fetchall()
                }
        self.assertEqual(latest["FULL"], completed.isoformat())
        self.assertEqual(latest["LATE"], previous.isoformat())
        self.assertEqual(latest["SAME"], stored.isoformat())
        output.assert_any_call(
            "Public price refresh: 1 symbols updated for 2026-12-22, "
            "1 updated to an earlier session, 1 without a newer price."
        )


if __name__ == "__main__":
    unittest.main()
