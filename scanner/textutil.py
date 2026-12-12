"""Small string helpers shared by the filter and the sources."""

from __future__ import annotations

import html
import re
import unicodedata


def clean_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        for key in ("name", "title", "label", "text"):
            if value.get(key):
                return clean_text(value[key])
        return ""
    if isinstance(value, (list, tuple)):
        return " ".join(clean_text(item) for item in value if item)
    text = str(value)
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\u00a0", " ")
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", text).strip()


def norm(value: object) -> str:
    text = clean_text(value).lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def has_term(text: str, term: str) -> bool:
    """Match a phrase, or a single token on word boundaries."""
    if not text or not term:
        return False
    haystack = text.lower()
    needle = term.lower().strip()
    if not needle:
        return False
    if re.search(r"[\s.\-&/]", needle):
        return needle in haystack
    return re.search(rf"\b{re.escape(needle)}\b", haystack, flags=re.IGNORECASE) is not None


def has_any(text: str, terms: list[str]) -> str:
    for term in terms:
        if has_term(text, term):
            return term
    return ""


def excerpt(text: str, limit: int = 360) -> str:
    compact = clean_text(text)
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"
