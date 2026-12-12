"""LinkedIn jobs via the public no-cookie Apify actor."""

from __future__ import annotations

from typing import Any

from scanner.sources.common import posted, require_token, run_actor

ACTOR = "kaix/linkedin-jobs-scraper"
MAX_SECONDS = 2_592_000


def posted_seconds(days: int) -> int:
    return min(max(days, 1) * 86_400, MAX_SECONDS)


def search_inputs(rules: dict[str, Any], lookback_days: int) -> list[dict[str, Any]]:
    """Internship search in Kuala Lumpur and Selangor, plus small name searches elsewhere."""
    seconds = posted_seconds(lookback_days)
    inputs = [
        {
            "queries": list(rules.get("linkedin_queries") or ["internship"]),
            "locations": ["Kuala Lumpur", "Selangor"],
            "jobType": ["internship"],
            "datePostedSeconds": seconds,
            "fetchDetails": True,
            # "recent" makes this actor repeat the search for hour, day, week, and month.
            "sortBy": "relevant",
            "maxJobs": 0,
            "maxJobsPerSearch": 0,
        }
    ]
    for extra in rules.get("linkedin_name_searches") or []:
        queries = [item for item in (extra.get("queries") or []) if str(item).strip()]
        location = str(extra.get("location") or "").strip()
        if not queries or not location:
            continue
        cap = min(int(extra.get("max_jobs") or 50), 100)
        inputs.append(
            {
                "queries": queries,
                "locations": [location],
                "jobType": ["internship"],
                "datePostedSeconds": seconds,
                "fetchDetails": True,
                "sortBy": "relevant",
                "maxJobs": cap,
                "maxJobsPerSearch": cap,
            }
        )
    # Industrial training, attachment and trainee are often not tagged as
    # LinkedIn's internship type. Leave that filter off and decide locally.
    title_queries = [item for item in (rules.get("linkedin_title_queries") or []) if str(item).strip()]
    if title_queries:
        inputs.append(
            {
                "queries": title_queries,
                "locations": ["Kuala Lumpur", "Selangor"],
                "datePostedSeconds": seconds,
                "fetchDetails": True,
                "sortBy": "relevant",
                "maxJobs": 0,
                "maxJobsPerSearch": 0,
            }
        )
    return inputs


def fetch(rules: dict[str, Any], lookback_days: int, token: str) -> tuple[list[dict], str]:
    try:
        require_token(token)
    except Exception as exc:
        return [], str(exc)
    items: list[dict] = []
    errors: list[str] = []
    for payload in search_inputs(rules, lookback_days):
        timeout = 7200 if payload.get("maxJobsPerSearch") in (0, None) else 600
        try:
            items.extend(run_actor(ACTOR, payload, token, timeout_secs=timeout))
        except Exception as exc:
            errors.append(str(exc))
            place = ", ".join(payload.get("locations") or [])
            print(f"LinkedIn {place} 失败: {exc}", flush=True)
    if items:
        return [_normalize(item) for item in items], ""
    return [], "; ".join(errors)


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
