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


def search_payloads(rules: dict[str, Any], lookback_days: int) -> list[dict[str, Any]]:
    """Full listings for Kuala Lumpur and Selangor, plus small name searches elsewhere."""
    window = posted_within_bucket(lookback_days)
    keywords = [item for item in (rules.get("jobstreet_keywords") or []) if str(item).strip()]
    payloads: list[dict[str, Any]] = []
    for location in ("Kuala Lumpur", "Selangor"):
        payload: dict[str, Any] = {
            "location": location,
            "country": "MY",
            "postedWithinDays": window,
            "sortBy": "date",
            "includeDescription": True,
            "maxJobsPerSearch": 10000,
            "maxItems": 10000,
        }
        # An empty keyword list asks JobStreet for every job in that location.
        if keywords:
            payload["keywords"] = keywords
        payloads.append(payload)
    for extra in rules.get("jobstreet_name_searches") or []:
        names = [item for item in (extra.get("keywords") or []) if str(item).strip()]
        location = str(extra.get("location") or "").strip()
        if not names or not location:
            continue
        cap = min(int(extra.get("max_jobs") or 80), 200)
        payloads.append(
            {
                "location": location,
                "country": "MY",
                "keywords": names,
                "postedWithinDays": window,
                "sortBy": "date",
                "includeDescription": True,
                "maxJobsPerSearch": cap,
                "maxItems": cap,
            }
        )
    return payloads


def fetch(rules: dict[str, Any], lookback_days: int, token: str) -> tuple[list[dict], str]:
    try:
        require_token(token)
    except Exception as exc:
        return [], str(exc)
    items: list[dict] = []
    errors: list[str] = []
    for payload in search_payloads(rules, lookback_days):
        try:
            items.extend(run_actor(ACTOR, payload, token, timeout_secs=3600))
        except Exception as exc:
            errors.append(str(exc))
            print(f"JobStreet {payload.get('location')} 失败: {exc}", flush=True)
    if items:
        return [_normalize(item) for item in items], ""
    return [], "; ".join(errors)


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
