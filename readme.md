# Savannah Informatics Clinic Appointment Booking System

## Purpose

This project is a REST API for booking, cancelling, and rescheduling appointments at a clinic with five doctors. The repository currently contains the accepted system design only; application code, migrations, and database tables are not implemented yet.

See [docs/system-design.md](docs/system-design.md) for the full design.

## Technology Stack

- Python 3.15+
- FastAPI
- Pydantic
- SQLAlchemy 2.x
- PostgreSQL 19
- Psycopg 3
- Alembic
- Pytest and HTTPX
- Render
- GitHub Actions

## Architecture

The implementation will preserve this layered structure:

```text
api/routes -> schemas -> services -> models/database
                           |
                      core utilities
```

Availability is calculated dynamically from doctor working periods and active appointments. Slots are not stored as permanent records.

## Database Design

Entities are:

- `doctors`
- `patients`
- `doctor_working_hours`
- `appointments`

Database integrity uses timezone-aware timestamps, foreign keys, check constraints, a partial unique index for exact active `(doctor_id, start_time)` values, and a PostgreSQL exclusion constraint for overlapping active intervals.

Foreign-key deletion behavior:

- Doctor working hours: `ON DELETE CASCADE`.
- Doctor appointments: `ON DELETE RESTRICT`.
- Patient appointments: `ON DELETE RESTRICT`.

This preserves appointment history and referential consistency.

## API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/appointments` | Book an appointment |
| GET | `/doctors/{doctor_id}/availability?date=YYYY-MM-DD` | Retrieve available 30-minute slots |
| PATCH | `/appointments/{appointment_id}/cancel` | Cancel an appointment |
| PATCH | `/appointments/{appointment_id}/reschedule` | Change only `new_start_time` while retaining the original doctor and patient |
| GET | `/patients/{patient_id}/appointments` | Retrieve upcoming appointments |

Status codes:

- `201`: successful booking.
- `200`: successful availability, cancellation, rescheduling, or patient retrieval.
- `404`: missing resource.
- `409`: existing booking conflict or invalid appointment state, including rescheduling a cancelled appointment.
- `422`: invalid request value or scheduling-rule violation.

All application errors use:

```json
{
  "detail": "Human-readable error message",
  "code": "stable_error_code"
}
```

FastAPI/Pydantic request-validation errors are normalized to this envelope.

## Key Business Rules

- Appointments are exactly 30 minutes.
- Fixed clinic-local boundaries are `:00` and `:30`.
- Starts must fit completely within one configured working period.
- Past and less-than-one-hour starts cannot be booked or used for rescheduling.
- Multiple periods can represent breaks on a weekday.
- Overlapping periods, invalid periods, and periods shorter than 30 minutes are rejected during working-hours configuration.
- Only active appointments block availability.
- Cancellation requires a reason and releases the slot.
- A cancelled appointment cannot be rescheduled.
- Rescheduling retains the original doctor and patient.
- Failure to reschedule preserves the original appointment.
- The clinic timezone is Africa/Nairobi; stored timestamps are UTC-aware `TIMESTAMPTZ` values.
- Active appointment constraints protect against concurrent exact-start and overlapping bookings.

## Concurrency

The exact-start partial unique index prevents duplicate active appointments for the same doctor and start time. PostgreSQL GiST exclusion support protects against overlapping active intervals using half-open `[start_time, end_time)` ranges and doctor identity. Constraint violations are mapped to HTTP 409.

The migration must enable `btree_gist`, verify existing active appointments do not overlap, add the exclusion constraint, and account for provider-managed PostgreSQL privileges.

## Development Seed Data

The development-only seed strategy provides five doctors, sample working periods, and synthetic patient records. It contains no real patient information and uses stable keys or upserts so it is safe to run repeatedly without duplicate records. It must remain separate from production startup and data.

## Security Clarification

Authentication and authorization are outside the assessment implementation scope. Public demonstration data must use only synthetic patient information. The application is not suitable for storing real patient or medical information without authentication and authorization. Patient appointment retrieval requires additional access control before production use.

## Local Development

The virtual environment is `.venv`. Create a local `.env` from `.env.example` and put the real password only in `.env`. Never commit `.env` or credentials.

## Testing Approach

Executed tests cover Pydantic validation, SQLAlchemy constraints, service rules, HTTP contracts, timezone boundaries, overlap protection, concurrent booking conflicts, cancellation, rescheduling rollback, and idempotent seed data.

The suite runs against `clinic_booking_test`, not `clinic_booking`. Run:

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

See [docs/test-traceability.md](docs/test-traceability.md) for the requirement-to-test matrix.

## Deployment and CI/CD

Render is the planned deployment provider. GitHub Actions runs migrations and tests against an isolated PostgreSQL test database for pull requests. Merges to `main` run the same checks and, after they pass, invoke the `RENDER_DEPLOY_HOOK` repository secret.

The Render configuration uses:

- build: `pip install -r requirements.txt`
- pre-deploy: `alembic upgrade head`
- start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- health check: `/health`
# Shanice-Hospital-Booking-System
