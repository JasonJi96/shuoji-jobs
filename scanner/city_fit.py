"""Suitability filter for the city LinkedIn scans.

This file does not read profile/rules.yaml and does not use the Kuala Lumpur
employer list. Add a city in profile/city_linkedin.yaml and run LinkedIn only.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from scanner.filter import date_fit
from scanner.textutil import clean_text, has_term


def search_input(rules: dict[str, Any], lookback_days: int) -> dict[str, Any]:
    """One LinkedIn search per query and city. No employer filter, no job type."""
    seconds = min(max(int(lookback_days), 1) * 86_400, 2_592_000)
    geo_ids = [str(city.get("geo_id") or "").strip() for city in rules.get("cities") or []]
    geo_ids = [item for item in geo_ids if item]
    queries = [str(item).strip() for item in (rules.get("queries") or []) if str(item).strip()]
    return {
        "queries": queries,
        "geoIds": geo_ids,
        "datePostedSeconds": seconds,
        "fetchDetails": True,
        "sortBy": "relevant",
        "maxJobs": 0,
        "maxJobsPerSearch": 0,
    }


def _contains(text: str, term: str) -> bool:
    if not text or not term:
        return False
    if re.search(r"[\u4e00-\u9fff]", term):
        return term.casefold() in text.casefold()
    return has_term(text, term)


def _first(text: str, terms: list[str]) -> str:
    for term in terms:
        if _contains(text, str(term)):
            return str(term)
    return ""


def _window(rules: dict[str, Any]):
    window = rules.get("window") or {}
    start = datetime.strptime(window.get("start", "2027-01-01"), "%Y-%m-%d").date()
    end = datetime.strptime(window.get("end", "2027-07-31"), "%Y-%m-%d").date()
    return start, end


def _city_label(location: str, rules: dict[str, Any]) -> str:
    for city in rules.get("cities") or []:
        if _first(location, list(city.get("terms") or [])):
            return str(city.get("label") or "")
    return ""


def _industries(job: dict[str, Any]) -> str:
    parts = [clean_text(job.get("industries"))]
    criteria = job.get("criteria")
    if isinstance(criteria, dict):
        parts.append(clean_text(criteria.get("Industries") or criteria.get("industries")))
    return "\n".join(part for part in parts if part)


def _named(track: dict[str, Any]) -> tuple[str, str]:
    return str(track.get("category") or ""), str(track.get("label") or track.get("category") or "")


def _track(company_title: str, description: str, industries: str, rules: dict[str, Any]) -> tuple[str, str] | None:
    if _first(industries, list(rules.get("food_industries") or [])) and not _first(company_title, ["hotel", "hotels", "resort", "hospitality", "酒店", "度假"]):
        return None
    tracks = list(rules.get("tracks") or [])
    # Company and title decide the direction before a travel-industry label can override a resort.
    for track in tracks:
        if _first(company_title, list(track.get("terms") or [])):
            return _named(track)
    for track in tracks:
        if _first(industries, list(track.get("industries") or [])):
            return _named(track)
    for track in tracks:
        if _first(description, list(track.get("description_terms") or [])):
            return _named(track)
    return None


def screen_city(job: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any] | None:
    """Keep a posting only when it is an internship Jessie can take in one of these cities."""
    title = clean_text(job.get("title"))
    company = clean_text(job.get("company"))
    location = clean_text(job.get("location"))
    description = clean_text(job.get("description"))
    employment_type = clean_text(job.get("employment_type"))
    company_title = f"{company}\n{title}"

    if _first(title, list(rules.get("graduate_programmes") or [])):
        return None
    if not _first(title, list(rules.get("title_internship") or [])):
        return None
    if _first(title, list(rules.get("food_titles") or [])):
        return None

    city = _city_label(location, rules)
    if not city:
        return None

    track = _track(company_title, description, _industries(job), rules)
    if track is None:
        return None
    category, label = track

    start, end = _window(rules)
    fit = date_fit(f"{title}\n{description}", start, end)
    if fit is None:
        return None

    return {
        "source": job.get("source") or "linkedin",
        "external_id": str(job.get("external_id") or ""),
        "title": title,
        "company": company,
        "location": location,
        "city": city,
        "url": clean_text(job.get("url")),
        "posted_at": clean_text(job.get("posted_at")),
        "description": description,
        "category": category,
        "direction": label,
        "date_fit": fit,
    }
