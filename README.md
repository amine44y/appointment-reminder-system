# Appointment Reminder System

A dependency-free Python CLI for appointment-based businesses that need a
reliable local schedule and reviewable reminder messages.

It is designed for small clinics, salons, training centers, tutors, repair
shops, and similar teams that book clients against a staff member, room,
chair, or other limited resource.

> This tool generates reminder files. It does **not** send SMS, WhatsApp, or
> email messages automatically.

## Features

- SQLite storage using only the Python standard library
- Clients with phone validation and preferred reminder language
- Services with duration and optional price
- Appointment booking with overlap prevention per resource/staff member
- Status tracking: `scheduled`, `completed`, and `cancelled`
- Upcoming appointment listing with optional day/status filters
- Reminder generation in Arabic, French, and English
- Reminder export to TXT or CSV for the next N hours
- Fictional demo data for safe evaluation
- Unit tests and GitHub Actions workflow for Python 3.10–3.12

## Quick start

No installation is required to run the demo from the repository root:

```bash
python3 appointment_reminders.py --db demo.db demo
python3 appointment_reminders.py --db demo.db list --days 7
python3 appointment_reminders.py --db demo.db reminders --hours 48
python3 appointment_reminders.py --db demo.db export-reminders \
  --hours 48 --format csv --output reminders.csv
```

The demo creates four fictional clients, three services, and four future
appointments. Running `demo` again on a database that already contains
appointments changes nothing.

### Sample output

```text
Demo ready: 4 clients, 3 services, 4 appointments.
#1 | 2026-12-12 09:00-09:30 | Sara Benali (+213 555 010 101) | Dental check-up | Dr. Amrani | scheduled
#2 | 2026-12-12 11:00-11:45 | Yanis Martin (+33 6 12 34 56 78) | Haircut | Nadia - Salon | scheduled
#3 | 2026-12-12 13:00-14:00 | Emma Wilson (+44 7700 900123) | Python lesson | Room A | scheduled
```

Generated example files are available in
[`examples/reminders.txt`](examples/reminders.txt) and
[`examples/reminders.csv`](examples/reminders.csv).

## Manual workflow

```bash
# 1. Create the database
python3 appointment_reminders.py --db clinic.db init

# 2. Add a client and a service
python3 appointment_reminders.py --db clinic.db add-client \
  --name "Sara Benali" --phone "+213 555 010 101" --language ar
python3 appointment_reminders.py --db clinic.db add-service \
  --name "Dental check-up" --duration 30 --price 3000

# 3. Book against a staff member or room
python3 appointment_reminders.py --db clinic.db book \
  --client-id 1 --service-id 1 --resource "Dr. Amrani" \
  --start "2026-12-20 09:30"

# 4. Review upcoming appointments and export reminders
python3 appointment_reminders.py --db clinic.db list --days 7
python3 appointment_reminders.py --db clinic.db export-reminders \
  --hours 24 --format txt --output reminders.txt

# 5. Update status after the visit or cancellation
python3 appointment_reminders.py --db clinic.db complete --id 1
python3 appointment_reminders.py --db clinic.db cancel --id 2
```

Use `--help` on the main command or any subcommand for full options:

```bash
python3 appointment_reminders.py --help
python3 appointment_reminders.py book --help
```

## Reminder languages

Each client stores a preferred language:

- `ar` — Arabic
- `fr` — French
- `en` — English

An export can override the language for every reminder:

```bash
python3 appointment_reminders.py --db clinic.db export-reminders \
  --hours 24 --language fr --format csv --output reminders-fr.csv
```

## Architecture

```text
appointment_reminders.py       Compatibility entry point
appointment_system/
  __init__.py                  Package version
  cli.py                       Argument parsing and terminal output
  database.py                  SQLite connection and schema
  models.py                    Display-ready appointment model
  services.py                  Booking, status, listing, and demo logic
  messages.py                  Reminder templates and TXT/CSV export
  validation.py                Phone, language, and date/time validation
tests/
  test_appointment_system.py   Unit tests
examples/
  reminders.txt                Generated fictional example
  reminders.csv                Generated fictional example
```

The CLI is intentionally thin. Business rules live in `services.py`, message
wording lives in `messages.py`, and storage details stay in `database.py`.
That separation makes the core logic testable without invoking a subprocess.

## Data model

- `clients`: name, unique phone, preferred language
- `services`: unique name, duration in minutes, optional price
- `appointments`: client, service, resource, start/end time, status, notes

An appointment end time is calculated from the service duration. A new
scheduled appointment is rejected when it overlaps another scheduled
appointment for the same resource. Cancelled appointments free their slot.

## Tests

```bash
python3 -m compileall appointment_system appointment_reminders.py tests
python3 -m unittest discover -s tests -v
```

The test suite covers validation, overlap prevention, status transitions,
multilingual reminders, CSV export, duplicate phone rejection, past-booking
rejection, and idempotent demo seeding.

## Security and privacy notes

- Demo names and phone numbers are fictional.
- The SQLite database can contain real client phone numbers in production;
  protect the file with operating-system permissions and backups.
- Reminder exports contain names, phone numbers, and appointment details.
  Treat TXT/CSV exports as personal data and delete them when no longer needed.
- Phone validation checks format and digit count only. It does not prove that
  a number belongs to the client or that the client consented to messages.
- Before sending reminders through any channel, obtain consent and follow the
  channel provider's rules and local privacy requirements.
- The application makes no network requests.

## Limitations

- Single-user local CLI; there is no web interface, authentication, or role
  management.
- Dates and times are stored as local naive datetimes. Multi-time-zone teams
  should add explicit time-zone handling before production use.
- There is no recurring appointment support yet.
- There is no automatic SMS, WhatsApp, or email delivery.
- Concurrent writes from many processes are outside the intended use case;
  SQLite is best here for one operator or a small local workflow.
- Prices are stored as a simple numeric value without currency or tax logic.

## Roadmap

- Recurring appointments and exception dates
- Client/service edit and search commands
- Working-hours and holiday calendars per resource
- Time-zone-aware scheduling
- Import/export for clients and services
- Optional web interface
- Consent-aware integrations for approved messaging providers

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Release history is tracked in
[`CHANGELOG.md`](CHANGELOG.md).

## License

MIT. See [`LICENSE`](LICENSE).
