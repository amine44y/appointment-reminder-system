"""Domain models used by the appointment reminder system."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AppointmentView:
    """A joined, display-ready view of an appointment."""

    id: int
    client_name: str
    phone: str
    language: str
    service_name: str
    resource: str
    start_at: datetime
    end_at: datetime
    status: str
    notes: str = ""
