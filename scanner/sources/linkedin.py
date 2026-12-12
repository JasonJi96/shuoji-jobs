"""LinkedIn jobs via the public no-cookie Apify actor."""

from __future__ import annotations

from typing import Any

from scanner.sources.common import posted, require_token, run_actor

ACTOR = "kaix/linkedin-jobs-scraper"
MAX_SECONDS = 2_592_000


def posted_seconds(days: int) -> int:
    return min(max(days, 1) * 86_400, MAX_SECONDS)


def fetch(rules: dict[str, Any], lookback_days: int, token: str) -> tuple[list[dict], str]:
    try:
        require_token(token)
        items = run_actor(
            ACTOR,
            {
                "queries": list(rules.get("linkedin_queries") or ["internship"]),
                "locations": ["Kuala Lumpur", "Selangor"],
                "jobType": ["internship"],
                "datePostedSeconds": posted_seconds(lookback_days),
                "fetchDetails": True,
                # "recent" makes this actor repeat the search for hour, day, week, and month.
                "sortBy": "relevant",
                "maxJobs": 0,
                "maxJobsPerSearch": 0,
            },
            token,
            timeout_secs=7200,
        )
    except Exception as exc:
        return [], str(exc)
    return [_normalize(item) for item in items], ""


def _normalize(item: dict) -> dict:
    return {
        "source": "linkedin",
        "external_id": str(item.get("jobId") or item.get("id") or ""),
        "title": item.get("title") or "",
        "company": item.get("company") or "",
        "location": item.get("location") or "",
        "url": item.get("jobUrl") or item.get("url") or "",
        "posted_at": posted(item.get("postedDate")),
        "description": item.get("description") or "",
        "employment_type": item.get("employmentType") or "",
    }
