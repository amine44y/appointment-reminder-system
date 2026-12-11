import csv
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from appointment_system.database import connect, init_db
from appointment_system.messages import export_reminders, reminder_message
from appointment_system.services import (
    add_client,
    add_service,
    book_appointment,
    list_appointments,
    reminders_due,
    seed_demo,
    set_status,
)
from appointment_system.validation import parse_datetime, validate_phone


class AppointmentSystemTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        init_db(self.conn)
        self.now = datetime(2026, 12, 12, 8, 0)
        self.client_id = add_client(
            self.conn, "Sara Benali", "+213 555 010 101", "ar"
        )
        self.service_id = add_service(self.conn, "Dental check-up", 30, 3000)

    def tearDown(self):
        self.conn.close()

    def test_validates_phone_and_datetime(self):
        self.assertEqual(validate_phone("+213 555 010 101"), "+213 555 010 101")
        self.assertEqual(
            parse_datetime("2026-12-20T09:30"), datetime(2026, 12, 20, 9, 30)
        )
        with self.assertRaises(ValueError):
            validate_phone("123")
        with self.assertRaises(ValueError):
            parse_datetime("20/12/2026 09:30")

    def test_prevents_overlap_for_same_resource(self):
        start = self.now + timedelta(days=1)
        book_appointment(
            self.conn, self.client_id, self.service_id, "Dr. Amrani", start, now=self.now
        )
        with self.assertRaisesRegex(ValueError, "overlapping"):
            book_appointment(
                self.conn,
                self.client_id,
                self.service_id,
                "Dr. Amrani",
                start + timedelta(minutes=15),
                now=self.now,
            )
        # A different resource can use the same time slot.
        other_id = book_appointment(
            self.conn,
            self.client_id,
            self.service_id,
            "Dr. Other",
            start + timedelta(minutes=15),
            now=self.now,
        )
        self.assertGreater(other_id, 0)

    def test_cancelled_appointment_frees_slot_and_status_is_tracked(self):
        start = self.now + timedelta(days=1)
        first = book_appointment(
            self.conn, self.client_id, self.service_id, "Room A", start, now=self.now
        )
        set_status(self.conn, first, "cancelled")
        second = book_appointment(
            self.conn, self.client_id, self.service_id, "Room A", start, now=self.now
        )
        set_status(self.conn, second, "completed")

        appointments = list_appointments(
            self.conn, upcoming_only=False, now=self.now
        )
        self.assertEqual(
            {item.id: item.status for item in appointments},
            {first: "cancelled", second: "completed"},
        )
        with self.assertRaises(ValueError):
            set_status(self.conn, second, "cancelled")

    def test_generates_multilingual_reminders_and_exports_csv(self):
        start = self.now + timedelta(hours=3)
        book_appointment(
            self.conn, self.client_id, self.service_id, "Dr. Amrani", start, now=self.now
        )
        due = reminders_due(self.conn, 24, now=self.now)
        self.assertEqual(len(due), 1)
        self.assertIn("نذكّرك", reminder_message(due[0]))
        self.assertIn("Bonjour", reminder_message(due[0], "fr"))
        self.assertIn("reminder", reminder_message(due[0], "en"))

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "reminders.csv"
            self.assertEqual(export_reminders(due, output, "csv"), 1)
            with output.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["client_name"], "Sara Benali")
            self.assertEqual(rows[0]["language"], "ar")

    def test_demo_seed_is_fictional_and_idempotent(self):
        conn = connect(":memory:")
        try:
            result = seed_demo(conn, now=self.now)
            self.assertEqual(result["clients"], 4)
            self.assertEqual(result["services"], 3)
            self.assertEqual(result["appointments"], 4)
            self.assertEqual(seed_demo(conn, now=self.now)["skipped"], 1)
            self.assertEqual(len(reminders_due(conn, 48, now=self.now)), 3)
        finally:
            conn.close()

    def test_rejects_past_booking_and_duplicate_phone(self):
        with self.assertRaises(ValueError):
            book_appointment(
                self.conn,
                self.client_id,
                self.service_id,
                "Room A",
                self.now - timedelta(hours=1),
                now=self.now,
            )
        with self.assertRaises(ValueError):
            add_client(self.conn, "Another Sara", "+213 555 010 101", "fr")


if __name__ == "__main__":
    unittest.main()
