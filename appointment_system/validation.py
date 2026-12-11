"""Input validation and date/time parsing helpers."""

from __future__ import annotations

import re
from datetime import datetime

LANGUAGES = {"ar", "fr", "en"}
STATUSES = {"scheduled", "completed", "cancelled"}
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s().-]{6,20}$")


def validate_phone(phone: str) -> str:
    """Return a normalized phone number or raise ``ValueError``.

    This is intentionally a light validation layer: it checks shape and digit
    count, but it does not claim that a number is assigned or reachable.
    """

    cleaned = re.sub(r"\s+", " ", phone.strip())
    digits = re.sub(r"\D", "", cleaned)
    if not PHONE_RE.match(cleaned) or not (8 <= len(digits) <= 15):
        raise ValueError("Phone must contain 8 to 15 digits and may start with +.")
    return cleaned


def validate_language(language: str) -> str:
    """Validate and normalize a supported reminder language code."""

    normalized = language.strip().lower()
    if normalized not in LANGUAGES:
        raise ValueError("Language must be one of: ar, fr, en.")
    return normalized


def parse_datetime(value: str) -> datetime:
    """Parse ``YYYY-MM-DD HH:MM`` or the equivalent ISO ``T`` form."""

    text = value.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError(
        "Date/time must use YYYY-MM-DD HH:MM, for example 2026-12-20 09:30."
    )


def format_dt(value: datetime) -> str:
    """Format a datetime for SQLite storage and CLI display."""

    return value.strftime("%Y-%m-%d %H:%M")
