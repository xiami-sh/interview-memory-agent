"""Simple spaced-repetition scheduler (SM-2 style) for interview memories."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Tuple


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def next_review(repetitions: int, interval_days: int, ease: float, quality: int,
                now: datetime | None = None) -> Tuple[int, int, float, str]:
    """Return (repetitions, interval_days, ease, due_at_iso) after a review.

    quality: 0-5 self-rated recall quality (>=3 means remembered).
    """
    if quality < 0 or quality > 5:
        raise ValueError("quality must be between 0 and 5")
    now = now or utc_now()
    if quality < 3:
        repetitions = 0
        interval_days = 1
    else:
        if repetitions == 0:
            interval_days = 1
        elif repetitions == 1:
            interval_days = 6
        else:
            interval_days = max(1, round(interval_days * ease))
        repetitions += 1
    ease = ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    ease = max(1.3, round(ease, 3))
    due_at = to_iso(now + timedelta(days=interval_days))
    return repetitions, interval_days, ease, due_at
