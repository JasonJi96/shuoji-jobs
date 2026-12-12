"""Prosple Malaysia. The site blocks plain requests, so this uses Playwright on Apify."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scanner.sources.common import require_token, run_actor

ACTOR = "apify/playwright-scraper"
PAGE_FUNCTION = (Path(__file__).with_name("prosple_page.js")).read_text(encoding="utf-8")


def fetch(rules: dict[str, Any], lookback_days: int, token: str) -> tuple[list[dict], str]:
    del lookback_days  # Prosple pages rarely expose a posted-within filter. The date rule runs later.
    try:
        require_token(token)
        start_urls = [{"url": url} for url in rules.get("prosple_start_urls") or []]
        items = run_actor(
            ACTOR,
            {
                "startUrls": start_urls,
                "linkSelector": "a[href*='/jobs-internships/']",
                "globs": [{"glob": "https://my.prosple.com/graduate-employers/**"}],
                "pageFunction": PAGE_FUNCTION,
                "proxyConfiguration": {"useApifyProxy": True, "apifyProxyGroups": ["RESIDENTIAL"]},
                "useChrome": True,
                "maxPagesPerCrawl": 150,
                "maxCrawlingDepth": 1,
                "maxConcurrency": 4,
                "pageLoadTimeoutSecs": 45,
                "pageFunctionTimeoutSecs": 45,
                "waitUntil": "domcontentloaded",
                "downloadMedia": False,
                "closeCookieModals": True,
                "respectRobotsTxtFile": False,
            },
            token,
            timeout_secs=1500,
        )
    except Exception as exc:
        return [], str(exc)
    jobs = []
    blocked = 0
    for item in items:
        if item.get("#error"):
            blocked += 1
            continue
        normalized = _normalize(item)
        if normalized:
            jobs.append(normalized)
    if not jobs and blocked:
        return [], "Prosple 拒绝访问（403），这次没有抓到岗位"
    return jobs, ""


def _normalize(item: dict) -> dict | None:
    if item.get("kind") != "job":
        return None
    title = item.get("title") or ""
    lowered = title.lower()
    if "past graduate" in lowered or lowered.startswith("404"):
        return None
    slug = item.get("employerSlug") or ""
    company = re.sub(r"[-_]+", " ", slug).strip()
    return {
        "source": "prosple",
        "external_id": item.get("url") or title,
        "title": title,
        "company": company,
        "location": item.get("location") or "",
        "url": item.get("url") or "",
        "posted_at": "",
        "description": item.get("text") or "",
        "employment_type": "",
    }
