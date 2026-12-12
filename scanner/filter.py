"""Keep a posting only when it is an internship Jessie can actually take."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from scanner.textutil import clean_text, has_any, has_term

WINDOW_START = date(2027, 1, 1)
WINDOW_END = date(2027, 7, 31)
# These count only in the title. "attachment" in a description is usually a file.
_TITLE_TRAINING = re.compile(
    r"\btrainees?\b|\bindustrial\s+attachment\b|\bstudent\s+attachment\b|\battachment\b",
    flags=re.IGNORECASE,
)
_MANAGEMENT_TRAINEE = re.compile(r"\bmanagement\s+trainee\b", flags=re.IGNORECASE)

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_MONTH = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
    r"nov(?:ember)?|dec(?:ember)?"
)
_DATE = (
    rf"(?:\d{{1,2}}\s+(?:{_MONTH})\s+20\d{{2}}"
    rf"|(?:{_MONTH})\s+\d{{1,2}},?\s+20\d{{2}}"
    rf"|(?:{_MONTH})\s+20\d{{2}}"
    rf"|\d{{1,2}}[/-]\d{{1,2}}[/-]20\d{{2}})"
)
_RANGE = re.compile(
    rf"({_DATE})\s*(?:to|until|through|–|—|-)\s*({_DATE})",
    flags=re.IGNORECASE,
)
_BETWEEN = re.compile(
    rf"between\s+({_DATE})\s+and\s+({_DATE})",
    flags=re.IGNORECASE,
)
_START_DURATION = re.compile(
    rf"(?:start(?:ing)?(?:\s+date)?|commenc\w*|from)\s*[:\-]?\s*({_DATE})"
    rf".{{0,50}}?(\d{{1,2}})\s*months?",
    flags=re.IGNORECASE,
)


def _last_day(year: int, month: int) -> date:
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)


def _parse_token(token: str, as_end: bool) -> date | None:
    text = clean_text(token)
    month_only = re.fullmatch(rf"({_MONTH})\s+(20\d{{2}})", text, flags=re.IGNORECASE)
    if month_only:
        month = _MONTHS[month_only.group(1).lower()]
        year = int(month_only.group(2))
        return _last_day(year, month) if as_end else date(year, month, 1)

    named = re.fullmatch(
        rf"(\d{{1,2}})\s+({_MONTH})\s+(20\d{{2}})",
        text,
        flags=re.IGNORECASE,
    )
    if named:
        return date(int(named.group(3)), _MONTHS[named.group(2).lower()], int(named.group(1)))

    named_us = re.fullmatch(
        rf"({_MONTH})\s+(\d{{1,2}}),?\s+(20\d{{2}})",
        text,
        flags=re.IGNORECASE,
    )
    if named_us:
        return date(int(named_us.group(3)), _MONTHS[named_us.group(1).lower()], int(named_us.group(2)))

    numeric = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](20\d{2})", text)
    if numeric:
        first, second, year = int(numeric.group(1)), int(numeric.group(2)), int(numeric.group(3))
        # Malaysian postings use day/month/year. Swap only when the first number cannot be a day.
        if first > 12 and second <= 12:
            day, month = first, second
        elif second > 12 and first <= 12:
            day, month = second, first
        else:
            day, month = first, second
        try:
            return date(year, month, day)
        except ValueError:
            return None
    return None


def find_ranges(text: str) -> list[tuple[date, date]]:
    """Return internship ranges that are actually written as a start and an end."""
    found: list[tuple[date, date]] = []
    source = text or ""
    for pattern in (_RANGE, _BETWEEN):
        for match in pattern.finditer(source):
            start = _parse_token(match.group(1), as_end=False)
            end = _parse_token(match.group(2), as_end=True)
            if start and end and end >= start:
                found.append((start, end))
    for match in _START_DURATION.finditer(source):
        start = _parse_token(match.group(1), as_end=False)
        if not start:
            continue
        months = int(match.group(2))
        end = _add_months(start, months)
        if end >= start:
            found.append((start, end))
    return found


def _add_months(start: date, months: int) -> date:
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, _last_day(year, month).day)
    return date(year, month, day)


def overlaps(start: date, end: date, window_start: date, window_end: date) -> bool:
    return start <= window_end and end >= window_start


def date_fit(text: str, window_start: date = WINDOW_START, window_end: date = WINDOW_END) -> str | None:
    ranges = find_ranges(text)
    if not ranges:
        return "unspecified"
    if any(overlaps(start, end, window_start, window_end) for start, end in ranges):
        return "overlap"
    return None


def _compile_internship(patterns: list[str]) -> re.Pattern[str]:
    joined = "|".join(f"(?:{pattern})" for pattern in patterns)
    return re.compile(joined, flags=re.IGNORECASE)


def _window(rules: dict[str, Any]) -> tuple[date, date]:
    window = rules.get("window") or {}
    start = datetime.strptime(window.get("start", "2027-01-01"), "%Y-%m-%d").date()
    end = datetime.strptime(window.get("end", "2027-07-31"), "%Y-%m-%d").date()
    return start, end


def _employer(title: str, company: str, description: str, rules: dict[str, Any]) -> tuple[str, str] | None:
    company_title = f"{company}\n{title}"
    full = f"{company_title}\n{description}"

    ota = has_any(company_title, rules.get("ota_brands") or [])
    if ota:
        return "ota", f"OTA · {ota}"

    tiktok = has_any(company_title, rules.get("tiktok_companies") or [])
    if tiktok:
        topic = has_any(full, rules.get("tiktok_topics") or [])
        if not topic:
            return None
        return "tiktok", f"TikTok 酒旅 · {topic}"

    # Cruise names are checked before hotel brands so "Resorts World Cruises"
    # is not swallowed by the hotel brand "Resorts World".
    for key, category, label in (
        ("cruise_brands", "cruise", "邮轮"),
        ("tourism_brands", "tourism", "旅游"),
        ("event_brands", "events", "赛事"),
        ("exhibition_brands", "exhibition", "会展"),
    ):
        hit = has_any(company_title, rules.get(key) or [])
        if hit:
            return category, f"{label} · {hit}"

    brand = has_any(company_title, rules.get("hotel_brands") or [])
    if brand:
        return "hotel", f"酒店 · {brand}"

    keyword = has_any(company_title, rules.get("hotel_keywords") or [])
    if keyword:
        return "hotel", f"酒店 · {keyword}"

    company_keyword = has_any(company, rules.get("hotel_company_keywords") or [])
    if company_keyword:
        return "hotel", f"酒店 · {company_keyword}"
    company_brand = has_any(company, rules.get("hotel_company_brands") or [])
    if company_brand:
        return "hotel", f"酒店 · {company_brand}"
    return None


def _location_note(location: str, text: str, rules: dict[str, Any], nationwide: bool = False) -> str | None:
    places = list(rules.get("klang_valley") or [])
    words = list(rules.get("klang_valley_words") or [])
    excluded = list(rules.get("excluded_places") or [])
    foreign = list(rules.get("foreign_places") or [])
    broad = list(rules.get("broad_location") or [])

    def is_klang(value: str) -> bool:
        return bool(has_any(value, places) or has_any(value, words))

    def is_excluded(value: str) -> bool:
        return bool(has_any(value, excluded))

    def keep_outside_klang(value: str) -> str | None:
        # Cruise and exhibition employers can sit in another Malaysian state.
        # A foreign city still drops, and this does not pull that state's full listing.
        if nationwide and not has_any(value, foreign):
            return ""
        return None

    loc = clean_text(location)
    if loc:
        if is_klang(loc):
            return ""
        if is_excluded(loc):
            return keep_outside_klang(loc)
        if has_any(loc, broad):
            return ""
        return None

    if is_klang(text):
        return ""
    if is_excluded(text):
        return keep_outside_klang(text)
    return "地点未标明"


def screen(job: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any] | None:
    """Return a kept posting, or None when it fails the school or date rules."""
    title = clean_text(job.get("title"))
    company = clean_text(job.get("company"))
    location = clean_text(job.get("location"))
    description = clean_text(job.get("description"))
    employment_type = clean_text(job.get("employment_type"))
    blob = "\n".join(part for part in (title, description, employment_type) if part)

    internship = _compile_internship(rules.get("internship_patterns") or [])
    # Management Trainee is a graduate programme, not the school's internship.
    if _MANAGEMENT_TRAINEE.search(title):
        return None
    title_is_training = bool(_TITLE_TRAINING.search(title))
    if not internship.search(blob) and not title_is_training:
        return None
    # JobStreet labels real internships as full time. Drop that label only when
    # the title itself is not an internship, so a full-time job that merely asks
    # for past internship experience does not get through.
    title_is_internship = bool(internship.search(title) or title_is_training)
    labeled_full_time = bool(re.search(r"\bfull[\s-]?time\b|\bpermanent\b", employment_type, flags=re.IGNORECASE))
    if labeled_full_time and not title_is_internship:
        return None
    # Kitchen and F&B roles are out even when the hotel itself matches.
    if has_any(title, rules.get("food_service_titles") or []):
        return None

    employer = _employer(title, company, description, rules)
    if employer is None:
        return None
    category, reason = employer

    note = _location_note(location, blob, rules, nationwide=category in {"cruise", "exhibition"})
    if note is None:
        return None

    window_start, window_end = _window(rules)
    fit = date_fit(blob, window_start, window_end)
    if fit is None:
        return None

    return {
        "source": job.get("source") or "",
        "external_id": str(job.get("external_id") or ""),
        "title": title,
        "company": company,
        "location": location,
        "url": clean_text(job.get("url")),
        "posted_at": clean_text(job.get("posted_at")),
        "description": description,
        "category": category,
        "date_fit": fit,
        "reason": reason,
        "location_note": note,
    }
