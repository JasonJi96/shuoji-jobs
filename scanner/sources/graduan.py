"""Graduan lists jobs inside the page JSON, so this collector does not need Apify."""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone

from scanner.textutil import clean_text

MAX_PAGES = 42


def fetch(lookback_days: int) -> tuple[list[dict], str]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    found: list[dict] = []
    try:
        for page in range(1, MAX_PAGES + 1):
            rows = _page(page)
            if not rows:
                break
            newest: datetime | None = None
            page_has_recent = False
            for row in rows:
                posted_at = _parse_time(row.get("date_publish") or row.get("date_created"))
                if posted_at and (newest is None or posted_at > newest):
                    newest = posted_at
                if posted_at and posted_at < cutoff:
                    continue
                page_has_recent = True
                found.append(_normalize(row))
            if newest and newest < cutoff:
                break
            if not page_has_recent and newest is None and page > 1:
                break
    except Exception as exc:
        return found, str(exc)
    return found, ""


def _page(page: int) -> list[dict]:
    url = f"https://graduan.com/job?page={page}"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        html = response.read().decode("utf-8", "replace")
    match = re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', html, flags=re.S)
    if not match:
        raise RuntimeError("Graduan 页面里没有职位数据")
    payload = json.loads(match.group(1))
    return ((payload.get("props") or {}).get("jobs") or {}).get("data") or []


def _normalize(row: dict) -> dict:
    company = row.get("company") or {}
    company_name = company.get("name") if isinstance(company, dict) else ""
    slug = row.get("slug") or {}
    url = slug.get("url") if isinstance(slug, dict) else ""
    kind = row.get("type") or {}
    kind_name = kind.get("name") if isinstance(kind, dict) else ""
    bits = [
        kind_name,
        clean_text(row.get("job_scope_html") or row.get("job_scope") or ""),
        clean_text(row.get("job_req_html") or row.get("job_req") or ""),
    ]
    if row.get("deadline"):
        bits.append(f"deadline {row.get('deadline')}")
    if row.get("internship_duration"):
        bits.append(f"duration {row.get('internship_duration')}")
    return {
        "source": "graduan",
        "external_id": str(row.get("id") or ""),
        "title": row.get("position_title") or "",
        "company": company_name or "",
        "location": row.get("google_map_address") or "",
        "url": url or "",
        "posted_at": clean_text(row.get("date_publish") or "")[:40],
        "description": "\n".join(bit for bit in bits if bit),
        "employment_type": kind_name,
    }


def _parse_time(value: object) -> datetime | None:
    text = clean_text(value)
    if not text:
        return None
    text = text.replace("Z", "+00:00")
    for candidate in (text, text.replace(" ", "T")):
        try:
            parsed = datetime.fromisoformat(candidate)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    return None
