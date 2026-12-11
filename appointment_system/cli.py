"""Command-line interface for the Appointment Reminder System."""

from __future__ import annotations

import argparse
import sqlite3
import sys

from .database import DEFAULT_DB, connect, init_db
from .messages import export_reminders, reminder_message
from .models import AppointmentView
from .services import (
    add_client,
    add_service,
    book_appointment,
    list_appointments,
    reminders_due,
    seed_demo,
    set_status,
)
from .validation import LANGUAGES, STATUSES, format_dt, parse_datetime


def print_appointments(appointments: list[AppointmentView]) -> None:
    """Print appointments in a compact, terminal-friendly table."""

    if not appointments:
        print("No appointments found.")
        return
    for item in appointments:
        print(
            f"#{item.id} | {format_dt(item.start_at)}-{item.end_at.strftime('%H:%M')} | "
            f"{item.client_name} ({item.phone}) | {item.service_name} | "
            f"{item.resource} | {item.status}"
        )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser with documented subcommands and examples."""

    parser = argparse.ArgumentParser(
        prog="appointment-reminders",
        description=(
            "Manage clients, services, and appointments in SQLite, then generate "
            "reviewable reminder messages in Arabic, French, or English."
        ),
        epilog=(
            "Examples:\n"
            "  appointment-reminders --db demo.db demo\n"
            "  appointment-reminders --db demo.db list --days 7\n"
            "  appointment-reminders --db demo.db export-reminders --hours 48 "
            "--format csv --output reminders.csv\n\n"
            "The tool never sends messages automatically."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB),
        help="SQLite database path (default: appointments.db)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create the database tables")
    sub.add_parser(
        "demo", help="Insert fictional demo clients, services, and appointments"
    )

    command = sub.add_parser("add-client", help="Add a client")
    command.add_argument("--name", required=True, help="Client full name")
    command.add_argument("--phone", required=True, help="Phone, optionally with +country code")
    command.add_argument(
        "--language",
        choices=sorted(LANGUAGES),
        default="en",
        help="Preferred reminder language: ar, fr, or en",
    )

    command = sub.add_parser("add-service", help="Add a bookable service")
    command.add_argument("--name", required=True, help="Service name")
    command.add_argument("--duration", type=int, required=True, help="Duration in minutes")
    command.add_argument("--price", type=float, default=0, help="Optional price")

    command = sub.add_parser("book", help="Book an appointment")
    command.add_argument("--client-id", type=int, required=True)
    command.add_argument("--service-id", type=int, required=True)
    command.add_argument(
        "--resource", required=True, help="Staff member, room, chair, or other resource"
    )
    command.add_argument("--start", required=True, help="Start time: YYYY-MM-DD HH:MM")
    command.add_argument("--notes", default="", help="Optional internal notes")

    command = sub.add_parser("list", help="List appointments")
    command.add_argument(
        "--all", action="store_true", help="Include past and non-scheduled appointments"
    )
    command.add_argument("--days", type=int, help="Only upcoming appointments within N days")
    command.add_argument("--status", choices=sorted(STATUSES), help="Filter by status")

    for name in ("cancel", "complete"):
        command = sub.add_parser(name, help=f"{name.title()} a scheduled appointment")
        command.add_argument("--id", type=int, required=True, help="Appointment id")

    command = sub.add_parser(
        "reminders", help="Print reminder messages due in the next N hours"
    )
    command.add_argument("--hours", type=int, default=24, help="Look-ahead window")
    command.add_argument(
        "--language", choices=sorted(LANGUAGES), help="Override each client's language"
    )

    command = sub.add_parser(
        "export-reminders", help="Export reminders due in the next N hours"
    )
    command.add_argument("--hours", type=int, default=24, help="Look-ahead window")
    command.add_argument("--format", choices=["txt", "csv"], default="txt")
    command.add_argument("--output", required=True, help="Output TXT or CSV path")
    command.add_argument(
        "--language", choices=sorted(LANGUAGES), help="Override each client's language"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""

    parser = build_parser()
    args = parser.parse_args(argv)
    conn = connect(args.db)
    try:
        init_db(conn)

        if args.command == "init":
            print(f"Database ready: {args.db}")
        elif args.command == "demo":
            result = seed_demo(conn)
            if result["skipped"]:
                print("Demo data skipped: appointments already exist.")
            else:
                print(
                    f"Demo ready: {result['clients']} clients, "
                    f"{result['services']} services, "
                    f"{result['appointments']} appointments."
                )
        elif args.command == "add-client":
            print(f"Client added: #{add_client(conn, args.name, args.phone, args.language)}")
        elif args.command == "add-service":
            print(
                f"Service added: #{add_service(conn, args.name, args.duration, args.price)}"
            )
        elif args.command == "book":
            appointment_id = book_appointment(
                conn,
                args.client_id,
                args.service_id,
                args.resource,
                parse_datetime(args.start),
                args.notes,
            )
            print(f"Appointment booked: #{appointment_id}")
        elif args.command == "list":
            print_appointments(
                list_appointments(
                    conn,
                    upcoming_only=not args.all,
                    days=args.days,
                    status=args.status,
                )
            )
        elif args.command == "cancel":
            set_status(conn, args.id, "cancelled")
            print(f"Appointment #{args.id} cancelled.")
        elif args.command == "complete":
            set_status(conn, args.id, "completed")
            print(f"Appointment #{args.id} completed.")
        elif args.command == "reminders":
            due = reminders_due(conn, args.hours)
            if not due:
                print("No reminders due.")
            for item in due:
                print(
                    f"#{item.id} | {item.phone} | "
                    f"{reminder_message(item, args.language)}"
                )
        elif args.command == "export-reminders":
            due = reminders_due(conn, args.hours)
            count = export_reminders(due, args.output, args.format, args.language)
            print(f"Exported {count} reminder(s) to {args.output}")
        return 0
    except (ValueError, sqlite3.Error, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
