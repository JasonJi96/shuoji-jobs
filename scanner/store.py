"""Merge screened postings into the JSON file the page reads."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scanner.textutil import excerpt, has_any, norm


def _place_key(location: str, location_note: str, rules: dict[str, Any]) -> str:
    if location_note == "地点未标明":
        return "unspecified"
    places = list(rules.get("klang_valley") or []) + list(rules.get("klang_valley_words") or [])
    if has_any(location, places):
        return "klang-valley"
    broad = list(rules.get("broad_location") or [])
    if has_any(location, ["remote", "work from home", "wfh"]):
        return "remote"
    if has_any(location, broad):
        return "malaysia"
    return norm(location)[:48] or "unspecified"


def make_id(company: str, title: str, place_key: str) -> str:
    raw = "|".join([norm(company), norm(title), place_key])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _prefer(current: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    current_text = current.get("description") or ""
    incoming_text = incoming.get("description") or ""
    if len(incoming_text) > len(current_text):
        return incoming
    if len(incoming_text) == len(current_text) and incoming.get("url") and not current.get("url"):
        return incoming
    return current


def collapse(screened: list[dict[str, Any]], rules: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per company + title + place. Keep the copy that has more text."""
    chosen: dict[str, dict[str, Any]] = {}
    for job in screened:
        place = _place_key(job.get("location") or "", job.get("location_note") or "", rules)
        job_id = make_id(job.get("company") or "", job.get("title") or "", place)
        row = dict(job)
        row["id"] = job_id
        row["sources"] = [job["source"]] if job.get("source") else []
        if job_id not in chosen:
            chosen[job_id] = row
            continue
        winner = _prefer(chosen[job_id], row)
        loser = row if winner is not row else chosen[job_id]
        sources = list(dict.fromkeys([*(winner.get("sources") or []), *(loser.get("sources") or [])]))
        winner = dict(winner)
        winner["sources"] = sources
        winner["id"] = job_id
        if not winner.get("source"):
            winner["source"] = sources[0] if sources else ""
        chosen[job_id] = winner
    return list(chosen.values())


def merge_jobs(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
    now: datetime,
) -> list[dict[str, Any]]:
    """Keep old rows. Refresh ones we saw again, and remember when a row first appeared."""
    stamp = now.astimezone(timezone.utc).isoformat()
    by_id = {row["id"]: dict(row) for row in existing if row.get("id")}
    for job in incoming:
        previous = by_id.get(job["id"])
        if previous is None:
            row = dict(job)
            row["first_seen_at"] = stamp
            row["last_seen_at"] = stamp
            row["excerpt"] = excerpt(row.get("description") or "")
            row.pop("description", None)
            by_id[job["id"]] = row
            continue
        winner = _prefer(
            {**previous, "description": previous.get("excerpt") or ""},
            {**job, "description": job.get("description") or ""},
        )
        sources = list(dict.fromkeys([*(previous.get("sources") or []), *(job.get("sources") or [])]))
        if previous.get("source"):
            sources = list(dict.fromkeys([previous["source"], *sources]))
        updated = dict(previous)
        if winner is not previous and len(job.get("description") or "") > len(previous.get("excerpt") or ""):
            updated.update(
                {
                    "title": job.get("title") or updated.get("title"),
                    "company": job.get("company") or updated.get("company"),
                    "location": job.get("location") or updated.get("location"),
                    "url": job.get("url") or updated.get("url"),
                    "posted_at": job.get("posted_at") or updated.get("posted_at"),
                    "category": job.get("category") or updated.get("category"),
                    "date_fit": job.get("date_fit") or updated.get("date_fit"),
                    "reason": job.get("reason") or updated.get("reason"),
                    "location_note": job.get("location_note", updated.get("location_note")),
                    "source": job.get("source") or updated.get("source"),
                    "external_id": job.get("external_id") or updated.get("external_id"),
                    "excerpt": excerpt(job.get("description") or ""),
                }
            )
        updated["sources"] = sources
        updated["last_seen_at"] = stamp
        updated["first_seen_at"] = previous.get("first_seen_at") or stamp
        by_id[job["id"]] = updated

    rows = list(by_id.values())
    rows.sort(key=lambda row: (row.get("posted_at") or "", row.get("first_seen_at") or ""), reverse=True)
    return rows


def load_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
