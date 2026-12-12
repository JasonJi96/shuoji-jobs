from datetime import datetime, timedelta, timezone

from scanner.schedule import resolve_lookback, should_skip
from scanner.sources.jobstreet import posted_within_bucket
from scanner.sources.linkedin import posted_seconds

RULES = {"interval_days": 3, "first_lookback_days": 30, "later_lookback_days": 4}
NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)


def test_first_run_looks_back_thirty_days():
    assert resolve_lookback(RULES, {}, None) == 30


def test_later_run_looks_back_four_days():
    state = {"last_success_at": "2026-12-01T00:00:00+00:00"}
    assert resolve_lookback(RULES, state, None) == 4


def test_explicit_lookback_wins():
    assert resolve_lookback(RULES, {}, 12) == 12


def test_scheduled_run_skips_inside_three_days():
    state = {"last_success_at": (NOW - timedelta(days=2)).isoformat()}
    assert should_skip(RULES, state, True, NOW) is True
    assert should_skip(RULES, state, False, NOW) is False


def test_scheduled_run_goes_ahead_after_three_days():
    state = {"last_success_at": (NOW - timedelta(days=3, hours=1)).isoformat()}
    assert should_skip(RULES, state, True, NOW) is False


def test_jobstreet_uses_the_smallest_bucket_that_covers_the_window():
    assert posted_within_bucket(30) == 31
    assert posted_within_bucket(4) == 7
    assert posted_within_bucket(3) == 3


def test_linkedin_window_is_capped_at_thirty_days():
    assert posted_seconds(4) == 4 * 86400
    assert posted_seconds(90) == 2592000
