"""Hiredly. The Apify actor is preferred; the public page is the fallback."""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from scanner.sources.common import posted, require_token, run_actor

ACTOR = "bibian/hiredly-jobs-scraper"
PAGE_URLS = (
    "https://my.hiredly.com/internship-jobs/in-kuala-lumpur?page={page}",
    "https://my.hiredly.com/internship-jobs/in-selangor?page={page}",
    "https://my.hiredly.com/internship-jobs/in-putrajaya?page={page}",
)


def fetch(rules: dict[str, Any], lookback_days: int, token: str) -> tuple[list[dict], str]:
    """Use the actor when it responds, and always add the public listing pages.

    The actor only returns its own classification search. The public pages
    cover internships that Hiredly files under another classification.
    """
    actor_rows: list[dict] = []
    actor_error = ""
    try:
        require_token(token)
        actor_rows = [_normalize_actor(item) for item in _from_actor(rules, lookback_days, token)]
    except Exception as exc:
        actor_error = str(exc)
    try:
        page_rows = _from_pages(lookback_days)
    except Exception as exc:
        if actor_rows:
            return actor_rows, ""
        return [], f"{actor_error}; 页面备用也失败: {exc}"
    return actor_rows + page_rows, ""


def _from_actor(rules: dict[str, Any], lookback_days: int, token: str) -> list[dict]:
    shared = {
        "states": ["Kuala Lumpur", "Selangor", "Putrajaya"],
        "employmentTypes": ["internship"],
        "publishedWithinDays": lookback_days,
        "includeDescriptions": True,
        "includeExternalListings": True,
    }
    hospitality = run_actor(
        ACTOR,
        {**shared, "specialisations": ["hospitality", "food-beverage"], "maxItems": 200},
        token,
    )
    names = rules.get("hiredly_ota_keywords") or ""
    brands = run_actor(
        ACTOR,
        {**shared, "keywords": names, "maxItems": 80},
        token,
    )
    return hospitality + brands


def _normalize_actor(item: dict) -> dict:
    city = item.get("city") or ""
    region = item.get("region") or ""
    location = item.get("locationLabel") or ", ".join(part for part in (city, region) if part)
    return {
        "source": "hiredly",
        "external_id": str(item.get("sourceId") or item.get("id") or ""),
        "title": item.get("title") or "",
        "company": item.get("companyName") or "",
        "location": location,
        "url": item.get("url") or item.get("applyUrl") or "",
        "posted_at": posted(item.get("datePosted")),
        "description": item.get("description") or item.get("summary") or "",
        "employment_type": item.get("employmentType") or "",
    }


def _from_pages(lookback_days: int) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    found: list[dict] = []
    seen: set[str] = set()
    for template in PAGE_URLS:
        for page in range(1, 9):
            url = template.format(page=page)
            payload = _read_next_data(url)
            jobs = ((payload.get("props") or {}).get("pageProps") or {}).get("jobs") or []
            if not jobs:
                break
            newest: datetime | None = None
            for job in jobs:
                external_id = str(job.get("id") or "")
                if external_id in seen:
                    continue
                active = _parse_time(job.get("activeAt"))
                if active and (newest is None or active > newest):
                    newest = active
                if active and active < cutoff:
                    continue
                seen.add(external_id)
                company = job.get("company") or {}
                slug = job.get("slug") or ""
                found.append(
                    {
                        "source": "hiredly",
                        "external_id": external_id,
                        "title": job.get("title") or "",
                        "company": company.get("name") if isinstance(company, dict) else "",
                        "location": job.get("location") or job.get("stateRegion") or "",
                        "url": f"https://my.hiredly.com/jobs/{slug}" if slug else "",
                        "posted_at": posted(job.get("activeAt")),
                        "description": job.get("gptSummary") or "",
                        "employment_type": job.get("jobType") or "Internship",
                    }
                )
            if newest and newest < cutoff:
                break
    return found


def _read_next_data(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        html = response.read().decode("utf-8", "replace")
    match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, flags=re.S)
    if not match:
        raise RuntimeError(f"Hiredly 页面没有数据: {url}")
    return json.loads(match.group(1))


def _parse_time(value: object) -> datetime | None:
    text = posted(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
