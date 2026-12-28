from __future__ import annotations

import unittest
from datetime import datetime, timezone

from bist_ai_radar.refresh_gate import refresh_due


def utc(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)


class RefreshGateTests(unittest.TestCase):
    def test_first_run_after_the_close_refreshes(self) -> None:
        self.assertTrue(refresh_due(utc(28, 15, 41), utc(27, 20)))

    def test_later_runs_the_same_evening_are_skipped(self) -> None:
        self.assertFalse(refresh_due(utc(28, 19), utc(28, 15, 50)))
        # After midnight in Istanbul the previous evening still counts.
        self.assertFalse(refresh_due(utc(28, 22), utc(28, 15, 50)))

    def test_punctual_early_run_waits_for_the_close(self) -> None:
        self.assertFalse(refresh_due(utc(28, 11, 41), utc(27, 16)))

    def test_missed_evening_is_caught_up_the_next_day(self) -> None:
        self.assertTrue(refresh_due(utc(29, 5), utc(27, 20)))
        self.assertTrue(refresh_due(utc(29, 5), None))


if __name__ == "__main__":
    unittest.main()
