from datetime import datetime, timedelta, timezone

from pathlib import Path

import yaml

from scanner.schedule import resolve_lookback, should_skip
from scanner.sources.jobstreet import posted_within_bucket, search_payloads
from scanner.sources.linkedin import posted_seconds, search_inputs

PROFILE = yaml.safe_load((Path(__file__).resolve().parents[1] / "profile" / "rules.yaml").read_text())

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


def test_other_states_are_name_searches_not_full_listings():
    jobstreet = search_payloads(PROFILE, 4)
    full = [item for item in jobstreet if item["location"] in ("Kuala Lumpur", "Selangor")]
    assert [item["location"] for item in full] == ["Kuala Lumpur", "Selangor"]
    assert all("keywords" not in item and item["maxItems"] == 10000 for item in full)
    named = [item for item in jobstreet if item["location"] == "Johor"]
    assert len(named) == 1
    assert named[0]["maxItems"] <= 80
    assert named[0]["keywords"] == ["Legoland", "Merlin Entertainments"]

    linkedin = search_inputs(PROFILE, 4)
    assert linkedin[0]["locations"] == ["Kuala Lumpur", "Selangor"]
    assert linkedin[0]["queries"] == ["internship"]
    assert linkedin[0]["jobType"] == ["internship"]
    johor = [item for item in linkedin if item["locations"] == ["Johor"]]
    assert len(johor) == 1 and johor[0]["maxJobs"] <= 50
    titles = [item for item in linkedin if "trainee" in item["queries"]]
    assert len(titles) == 1
    assert "jobType" not in titles[0]
    assert titles[0]["locations"] == ["Kuala Lumpur", "Selangor"]
