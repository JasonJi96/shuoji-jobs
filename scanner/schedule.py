"""Decide whether a run should start, and how far back it should look."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any


def parse_stamp(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def should_skip(rules: dict[str, Any], state: dict[str, Any], scheduled: bool, now: datetime) -> bool:
    if not scheduled:
        return False
    last = parse_stamp(state.get("last_success_at"))
    if last is None:
        return False
    interval = int(rules.get("interval_days") or 3)
    return now - last < timedelta(days=interval)


def resolve_lookback(
    rules: dict[str, Any],
    state: dict[str, Any],
    explicit: int | None,
) -> int:
    if explicit is not None:
        if explicit < 1:
            raise ValueError("回溯天数至少为 1")
        return explicit
    if not state.get("last_success_at"):
        return int(rules.get("first_lookback_days") or 30)
    return int(rules.get("later_lookback_days") or 4)
