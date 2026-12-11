"""Business logic for clients, services, appointments, and demo data."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from .database import init_db
from .models import AppointmentView
from .validation import STATUSES, format_dt, parse_datetime, validate_language, validate_phone

APPOINTMENT_SELECT = """
SELECT a.id, c.name AS client_name, c.phone, c.language,
       s.name AS service_name, a.resource, a.start_at, a.end_at,
       a.status, a.notes
FROM appointments a
JOIN clients c ON c.id = a.client_id
JOIN services s ON s.id = a.service_id
"""


def add_client(
    conn: sqlite3.Connection, name: str, phone: str, language: str = "en"
) -> int:
    """Add a client and return the new client id."""

    cleaned_name = name.strip()
    if len(cleaned_name) < 2:
        raise ValueError("Client name is too short.")
    cleaned_phone = validate_phone(phone)
    cleaned_language = validate_language(language)
    try:
        cursor = conn.execute(
            "INSERT INTO clients(name, phone, language) VALUES (?, ?, ?)",
            (cleaned_name, cleaned_phone, cleaned_language),
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"A client with phone {cleaned_phone} already exists.") from exc
    conn.commit()
    return int(cursor.lastrowid)


def add_service(
    conn: sqlite3.Connection, name: str, duration_minutes: int, price: float = 0
) -> int:
    """Add a bookable service and return the new service id."""

    cleaned_name = name.strip()
    if len(cleaned_name) < 2:
        raise ValueError("Service name is too short.")
    if duration_minutes <= 0 or duration_minutes > 24 * 60:
        raise ValueError("Duration must be between 1 and 1440 minutes.")
    if price < 0:
        raise ValueError("Price cannot be negative.")
    try:
        cursor = conn.execute(
            "INSERT INTO services(name, duration_minutes, price) VALUES (?, ?, ?)",
            (cleaned_name, duration_minutes, price),
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Service already exists: {cleaned_name}") from exc
    conn.commit()
    return int(cursor.lastrowid)


def _exists(conn: sqlite3.Connection, table: str, row_id: int) -> bool:
    """Return whether a row exists in a trusted internal table name."""

    if table not in {"clients", "services", "appointments"}:
        raise ValueError(f"Unsupported table: {table}")
    return (
        conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (row_id,)).fetchone()
        is not None
    )


def book_appointment(
    conn: sqlite3.Connection,
    client_id: int,
    service_id: int,
    resource: str,
    start_at: datetime,
    notes: str = "",
    *,
    now: datetime | None = None,
    allow_past: bool = False,
) -> int:
    """Book an appointment if the resource is free for the full duration.

    ``resource`` can be a staff member, room, chair, vehicle, or any other
    capacity-constrained unit. Overlap checks only consider scheduled
    appointments, so cancelled appointments free their slot.
    """

    cleaned_resource = resource.strip()
    if not cleaned_resource:
        raise ValueError("Resource/staff is required.")
    if not _exists(conn, "clients", client_id):
        raise ValueError(f"Client not found: {client_id}")

    service = conn.execute(
        "SELECT duration_minutes FROM services WHERE id = ?", (service_id,)
    ).fetchone()
    if service is None:
        raise ValueError(f"Service not found: {service_id}")

    current = now or datetime.now()
    if not allow_past and start_at <= current:
        raise ValueError("Appointment start must be in the future.")

    end_at = start_at + timedelta(minutes=int(service["duration_minutes"]))
    overlap = conn.execute(
        """
        SELECT id FROM appointments
        WHERE resource = ?
          AND status = 'scheduled'
          AND start_at < ?
          AND end_at > ?
        LIMIT 1
        """,
        (cleaned_resource, format_dt(end_at), format_dt(start_at)),
    ).fetchone()
    if overlap:
        raise ValueError(
            f"Resource '{cleaned_resource}' already has appointment "
            f"#{overlap['id']} overlapping this time."
        )

    cursor = conn.execute(
        """
        INSERT INTO appointments(client_id, service_id, resource, start_at, end_at, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            client_id,
            service_id,
            cleaned_resource,
            format_dt(start_at),
            format_dt(end_at),
            notes.strip(),
        ),
    )
    conn.commit()
    return int(cursor.lastrowid)


def set_status(conn: sqlite3.Connection, appointment_id: int, status: str) -> None:
    """Move a scheduled appointment to ``completed`` or ``cancelled``."""

    if status not in STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(sorted(STATUSES))}.")
    row = conn.execute(
        "SELECT status FROM appointments WHERE id = ?", (appointment_id,)
    ).fetchone()
    if row is None:
        raise ValueError(f"Appointment not found: {appointment_id}")
    if row["status"] != "scheduled" and row["status"] != status:
        raise ValueError(f"Appointment #{appointment_id} is already {row['status']}.")
    conn.execute(
        "UPDATE appointments SET status = ? WHERE id = ?", (status, appointment_id)
    )
    conn.commit()


def _row_to_view(row: sqlite3.Row) -> AppointmentView:
    return AppointmentView(
        id=int(row["id"]),
        client_name=row["client_name"],
        phone=row["phone"],
        language=row["language"],
        service_name=row["service_name"],
        resource=row["resource"],
        start_at=parse_datetime(row["start_at"]),
        end_at=parse_datetime(row["end_at"]),
        status=row["status"],
        notes=row["notes"] or "",
    )


def list_appointments(
    conn: sqlite3.Connection,
    *,
    upcoming_only: bool = True,
    days: int | None = None,
    status: str | None = None,
    now: datetime | None = None,
) -> list[AppointmentView]:
    """List appointments, optionally restricted to an upcoming window."""

    current = now or datetime.now()
    clauses: list[str] = []
    params: list[object] = []

    if upcoming_only:
        clauses.extend(["a.start_at >= ?", "a.status = 'scheduled'"])
        params.append(format_dt(current))
    if days is not None:
        if days <= 0:
            raise ValueError("Days must be positive.")
        clauses.append("a.start_at <= ?")
        params.append(format_dt(current + timedelta(days=days)))
    if status:
        if status not in STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(sorted(STATUSES))}.")
        clauses.append("a.status = ?")
        params.append(status)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"{APPOINTMENT_SELECT} {where} ORDER BY a.start_at, a.id", params
    ).fetchall()
    return [_row_to_view(row) for row in rows]


def reminders_due(
    conn: sqlite3.Connection, hours: int, *, now: datetime | None = None
) -> list[AppointmentView]:
    """Return scheduled appointments starting within the next ``hours``."""

    if hours <= 0:
        raise ValueError("Hours must be positive.")
    current = now or datetime.now()
    rows = conn.execute(
        f"""
        {APPOINTMENT_SELECT}
        WHERE a.status = 'scheduled'
          AND a.start_at >= ?
          AND a.start_at <= ?
        ORDER BY a.start_at, a.id
        """,
        (format_dt(current), format_dt(current + timedelta(hours=hours))),
    ).fetchall()
    return [_row_to_view(row) for row in rows]


def seed_demo(
    conn: sqlite3.Connection, *, now: datetime | None = None
) -> dict[str, int]:
    """Insert fictional demo data into an empty database.

    The command is intentionally conservative: if appointments already exist,
    it changes nothing. This prevents accidental demo rows in a real database.
    """

    init_db(conn)
    existing = conn.execute("SELECT COUNT(*) AS n FROM appointments").fetchone()["n"]
    if existing:
        return {"clients": 0, "services": 0, "appointments": 0, "skipped": 1}

    current = now or datetime.now()
    base = (current + timedelta(days=1)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )

    clients = [
        add_client(conn, "Sara Benali", "+213 555 010 101", "ar"),
        add_client(conn, "Yanis Martin", "+33 6 12 34 56 78", "fr"),
        add_client(conn, "Emma Wilson", "+44 7700 900123", "en"),
        add_client(conn, "Karim Haddad", "+213 555 010 104", "fr"),
    ]
    services = [
        add_service(conn, "Dental check-up", 30, 3000),
        add_service(conn, "Haircut", 45, 1500),
        add_service(conn, "Python lesson", 60, 2500),
    ]
    appointments = [
        book_appointment(conn, clients[0], services[0], "Dr. Amrani", base, now=current),
        book_appointment(
            conn, clients[1], services[1], "Nadia - Salon", base + timedelta(hours=2), now=current
        ),
        book_appointment(
            conn, clients[2], services[2], "Room A", base + timedelta(hours=4), now=current
        ),
        book_appointment(
            conn,
            clients[3],
            services[0],
            "Dr. Amrani",
            base + timedelta(days=1, hours=1),
            now=current,
        ),
    ]
    return {
        "clients": len(clients),
        "services": len(services),
        "appointments": len(appointments),
        "skipped": 0,
    }
