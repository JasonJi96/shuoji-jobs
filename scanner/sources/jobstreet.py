"""JobStreet Malaysia via its public search API actor."""

from __future__ import annotations

from typing import Any

from scanner.sources.common import posted, require_token, run_actor

ACTOR = "lergassy/jobstreet-jobs-scraper"
BUCKETS = (1, 3, 7, 14, 31)


def posted_within_bucket(days: int) -> int:
    for bucket in BUCKETS:
        if days <= bucket:
            return bucket
    return BUCKETS[-1]


def fetch(rules: dict[str, Any], lookback_days: int, token: str) -> tuple[list[dict], str]:
    try:
        require_token(token)
        window = posted_within_bucket(lookback_days)
        keywords = list(rules.get("jobstreet_keywords") or [])
        items: list[dict] = []
        for location in ("Kuala Lumpur", "Selangor"):
            found = run_actor(
                ACTOR,
                {
                    "keywords": keywords,
                    "location": location,
                    "country": "MY",
                    "postedWithinDays": window,
                    "sortBy": "date",
                    "includeDescription": True,
                    "maxJobsPerSearch": 30,
                },
                token,
                timeout_secs=1200,
            )
            items.extend(found)
    except Exception as exc:
        return [], str(exc)
    return [_normalize(item) for item in items], ""


def _normalize(item: dict) -> dict:
    description = item.get("description") or item.get("teaser") or ""
    return {
        "source": "jobstreet",
        "external_id": str(item.get("id") or ""),
        "title": item.get("title") or "",
        "company": item.get("companyName") or item.get("company") or "",
        "location": item.get("location") or "",
        "url": item.get("url") or "",
        "posted_at": posted(item.get("listedAt") or item.get("postedAt")),
        "description": description,
        "employment_type": item.get("workType") or "",
    }
