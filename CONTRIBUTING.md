# Contributing

Thanks for considering a contribution.

## Development setup

The project uses only the Python standard library.

```bash
python3 -m unittest discover -s tests -v
python3 appointment_reminders.py --db /tmp/demo.db demo
python3 appointment_reminders.py --db /tmp/demo.db list --days 7
```

## Guidelines

- Keep runtime dependencies at zero unless there is a strong reason to add one.
- Add or update tests for behavior changes.
- Use fictional names and phone numbers in examples and tests.
- Do not add automatic message sending without explicit consent controls, channel
  policy checks, rate limits, and clear documentation.
- Keep database changes backward compatible when practical, and document any
  migration requirement in `CHANGELOG.md`.
- Run compile checks and the full test suite before opening a pull request.

## Pull requests

Explain the problem, the change, and how you tested it. Small, focused pull
requests are easier to review than broad rewrites.
