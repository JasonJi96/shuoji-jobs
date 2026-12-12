from datetime import datetime, timezone

import yaml
from pathlib import Path

from scanner.store import collapse, merge_jobs

RULES = yaml.safe_load((Path(__file__).resolve().parents[1] / "profile" / "rules.yaml").read_text())
NOW = datetime(2026, 12, 13, 2, 0, tzinfo=timezone.utc)


def _screened(source, title="Front Office Intern", company="Marriott", description="short"):
    return {
        "source": source,
        "external_id": source,
        "title": title,
        "company": company,
        "location": "Kuala Lumpur",
        "url": f"https://example.com/{source}",
        "posted_at": "2026-12-01",
        "description": description,
        "category": "hotel",
        "date_fit": "unspecified",
        "reason": "酒店 · Marriott",
        "location_note": "",
    }


def test_same_role_from_two_sites_collapses_and_keeps_the_longer_text():
    rows = collapse(
        [
            _screened("linkedin", description="short"),
            _screened("jobstreet", description="a much longer description of the same front office internship"),
        ],
        RULES,
    )
    assert len(rows) == 1
    assert rows[0]["source"] == "jobstreet"
    assert set(rows[0]["sources"]) == {"linkedin", "jobstreet"}


def test_merge_preserves_first_seen_and_keeps_unseen_rows():
    incoming = collapse([_screened("linkedin", description="desk duties")], RULES)
    first = merge_jobs([], incoming, NOW)
    assert first[0]["first_seen_at"].startswith("2026-12-13")

    later = datetime(2026, 12, 16, tzinfo=timezone.utc)
    again = collapse([_screened("linkedin", description="desk duties")], RULES)
    other = collapse([_screened("hiredly", title="Concierge Intern", description="lobby")], RULES)
    merged = merge_jobs(first + [], again + other, later)
    by_title = {row["title"]: row for row in merged}
    assert by_title["Front Office Intern"]["first_seen_at"] == first[0]["first_seen_at"]
    assert by_title["Front Office Intern"]["last_seen_at"].startswith("2026-12-16")
    assert by_title["Concierge Intern"]["first_seen_at"].startswith("2026-12-16")
