"""Reminder message generation and file export.

This module deliberately does not send SMS, WhatsApp, or email messages.
Exports are reviewable files, which keeps consent, channel rules, and final
wording under human control.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from .models import AppointmentView
from .validation import format_dt, validate_language


def reminder_message(
    appointment: AppointmentView, language: str | None = None
) -> str:
    """Build a reminder in Arabic, French, or English."""

    lang = validate_language(language or appointment.language)
    date = appointment.start_at.strftime("%Y-%m-%d")
    time = appointment.start_at.strftime("%H:%M")

    if lang == "ar":
        return (
            f"مرحبًا {appointment.client_name}، نذكّرك بموعدك لخدمة "
            f"{appointment.service_name} يوم {date} على الساعة {time} "
            f"مع {appointment.resource}. إذا احتجت تغيير الموعد، رد على هذه الرسالة."
        )
    if lang == "fr":
        return (
            f"Bonjour {appointment.client_name}, nous vous rappelons votre rendez-vous "
            f"pour {appointment.service_name} le {date} à {time} avec "
            f"{appointment.resource}. Répondez à ce message si vous devez le déplacer."
        )
    return (
        f"Hello {appointment.client_name}, this is a reminder for your "
        f"{appointment.service_name} appointment on {date} at {time} with "
        f"{appointment.resource}. Reply to this message if you need to reschedule."
    )


def export_reminders(
    appointments: Iterable[AppointmentView],
    output_path: str | Path,
    fmt: str = "txt",
    language: str | None = None,
) -> int:
    """Export reminders to TXT or CSV and return the number exported."""

    normalized_format = fmt.lower()
    if normalized_format not in {"txt", "csv"}:
        raise ValueError("Export format must be txt or csv.")

    items = list(appointments)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if normalized_format == "csv":
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "appointment_id",
                    "client_name",
                    "phone",
                    "language",
                    "service",
                    "resource",
                    "start_at",
                    "message",
                ],
            )
            writer.writeheader()
            for item in items:
                lang = validate_language(language or item.language)
                writer.writerow(
                    {
                        "appointment_id": item.id,
                        "client_name": item.client_name,
                        "phone": item.phone,
                        "language": lang,
                        "service": item.service_name,
                        "resource": item.resource,
                        "start_at": format_dt(item.start_at),
                        "message": reminder_message(item, lang),
                    }
                )
    else:
        lines: list[str] = []
        for item in items:
            lines.extend(
                [
                    f"Appointment #{item.id} | {format_dt(item.start_at)} | {item.phone}",
                    reminder_message(item, language),
                    "",
                ]
            )
        path.write_text(
            "\n".join(lines).rstrip() + ("\n" if lines else ""), encoding="utf-8"
        )
    return len(items)
