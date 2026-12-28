"""Decide whether a scheduled refresh still has work to do.

GitHub starts scheduled runs hours late, so the workflow is scheduled several
times. Only the first run after each evening's cutoff refreshes the bot.
"""
from __future__ import annotations

import sys
from datetime import datetime, time, timedelta, timezone

from .public_research import ISTANBUL

# The full session closes at 18:10 and the price source lags by about 15 minutes.
READY_TIME = time(18, 30)


def refresh_due(now: datetime, last_published: datetime | None) -> bool:
    local = now.astimezone(ISTANBUL)
    cutoff = datetime.combine(local.date(), READY_TIME, tzinfo=ISTANBUL)
    if local < cutoff:
        cutoff -= timedelta(days=1)
    return last_published is None or last_published < cutoff


def main() -> None:
    raw = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    last_published = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else None
    print(f"due={str(refresh_due(datetime.now(timezone.utc), last_published)).lower()}")


if __name__ == "__main__":
    main()
