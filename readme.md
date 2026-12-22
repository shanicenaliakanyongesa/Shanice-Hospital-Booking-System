# Savannah Clinic Appointment Booking API

A REST API for booking, canceling, rescheduling, and reviewing clinic appointments.
It provides a seven-endpoint assessment implementation for five synthetic doctors and
synthetic patient records.

The API uses 30-minute, fixed-grid appointments and PostgreSQL database constraints to
prevent concurrent duplicate or overlapping active bookings.

## Live Application

- GitHub repository: https://github.com/shanicenaliakanyongesa/Shanice-Hospital-Booking-System
- Production API: https://shanice-hospital-booking-system.onrender.com
- Swagger UI: https://shanice-hospital-booking-system.onrender.com/docs
- ReDoc: https://shanice-hospital-booking-system.onrender.com/redoc
- OpenAPI JSON: https://shanice-hospital-booking-system.onrender.com/openapi.json

These are supplied deployment addresses. This repository's local audit does not claim
or perform live endpoint verification.

## Technology Stack

| Technology | Role |
|---|---|
| Python | Application runtime |
| FastAPI | HTTP routing, dependency injection, OpenAPI generation |
| Pydantic | Request validation and response serialization |
| SQLAlchemy 2.x | PostgreSQL models, ORM queries, transactions |
| Psycopg 3 | PostgreSQL database driver |
| PostgreSQL / Neon | Persistent storage and concurrency constraints |
| Alembic | Schema migrations |
| Pytest / HTTPX | Unit, integration, constraint, and HTTP testing |
| GitHub Actions | Test and deployment automation |
| Render | Hosted web application |

FastAPI provides typed route contracts and built-in API documentation. PostgreSQL is
the source of truth for transactional booking integrity and supports the native
partial unique index and GiST overlap constraints used by this system.

## Architecture

```mermaid
flowchart LR
    Client --> Routes[API Routes]
    Routes --> Schemas[Pydantic Schemas]
    Schemas --> Services[Business Services]
    Services --> Models[SQLAlchemy Models]
    Models --> DB[(Neon PostgreSQL)]
    Config[Core Configuration] --> Routes
    Config --> Services
    Config --> DB
```

- `app/api/routes`: HTTP validation, dependency invocation, status codes, and response mapping.
- `app/schemas`: Pydantic request and response models.
- `app/services`: timezone, scheduling, conflict, cancellation, and rescheduling rules.
- `app/models`: SQLAlchemy mapped entities.
- `app/db`: engine, sessions, dependency management, rollback behavior, and readiness checks.
- `app/core`: settings and Africa/Nairobi timezone utilities.
- `app/main.py`: application factory, middleware, health endpoints, and exception handling.

See [system design](docs/system-design.md) and [test traceability](docs/test-traceability.md).

## Database Design

Tables:

- `doctors`
- `patients`
- `doctor_working_hours`
- `appointments`

Relationships:

- A doctor has many working-hour periods and many appointments.
- A patient has many appointments.
- Working hours are deleted with the doctor.
- Doctor and patient appointments use `ON DELETE RESTRICT`.

Appointment timestamps are timezone-aware `TIMESTAMPTZ` values. The partial unique
index prevents two active appointments for the same doctor and exact start:

```sql
CREATE UNIQUE INDEX uq_active_appointment_doctor_start
ON appointments (doctor_id, start_time)
WHERE status = 'active';
```

The GiST exclusion constraint prevents overlapping active intervals:

```sql
EXCLUDE USING gist (
    doctor_id WITH =,
    tstzrange(start_time, end_time, '[)') WITH &&
)
WHERE (status = 'active')
```

The exact-duration, end-after-start, status, and cancellation checks are database
constraints. Application validation is not the only concurrency safeguard.

## API Overview

### Error format

Application errors and normalized request-validation errors use:

```json
{
  "detail": "Human-readable message",
  "code": "stable_error_code"
}
```

### `POST /appointments`

Books a 30-minute active appointment.

- Body: `patient_id`, `doctor_id`, `start_time`
- Success: `201` with `AppointmentResponse`
- `404`: patient or doctor not found
- `409`: inactive doctor or appointment conflict
- `422`: timezone, alignment, past, too-soon, or working-hours violation

Example:

```json
{
  "patient_id": "2a1fc60b-3f8f-4f36-a7c9-f4e8e4f12a11",
  "doctor_id": "bb0f7e58-dcde-4be1-a6e5-51b8c8b28b31",
  "start_time": "2026-12-23T09:00:00+03:00"
}
```

### `GET /doctors/{doctor_id}/availability`

Calculates available 30-minute UTC intervals for a Nairobi calendar date.

- Parameter: `date=YYYY-MM-DD`
- Success: `200` with `doctor_id`, `date`, `timezone`, and `available_slots`
- `404`: doctor not found
- `409`: doctor is inactive
- `422`: invalid date

Past and less-than-one-hour-ahead slots are excluded.

### `PATCH /appointments/{appointment_id}/cancel`

Cancels an active appointment while preserving history.

- Body: `{"reason": "Synthetic cancellation reason"}`
- Success: `200`
- `404`: appointment not found
- `409`: appointment already cancelled
- `422`: missing or blank reason

Cancellation sets status to `cancelled`, which releases its availability slot.

### `PATCH /appointments/{appointment_id}/reschedule`

Changes only the appointment's start and end times.

- Body: `{"new_start_time": "2026-12-23T10:00:00+03:00"}`
- Success: `200`
- `404`: appointment not found
- `409`: cancelled appointment or replacement conflict
- `422`: invalid replacement time or slot

A failed reschedule does not change the original appointment.

### `GET /patients/{patient_id}/appointments`

Returns upcoming active appointments sorted by start time ascending.

- Parameters: optional `limit` (default `100`, maximum `500`) and `offset`
- Success: `200` array of patient appointment summaries
- `404`: patient not found
- `422`: invalid pagination

Cancelled and past appointments are excluded. Doctor information is joined in the
appointment query.

### `GET /health`

Returns `200`:

```json
{"status": "ok"}
```

### `GET /health/ready`

Checks PostgreSQL connectivity.

- Ready: `200` with `status` and `database` fields
- Unavailable: `503` with the shared `detail`/`code` error format

## Booking Business Rules

- Appointments are exactly 30 minutes.
- Starts must use clinic-local `:00` or `:30` boundaries.
- Booking and rescheduling timestamps must include timezone information; naive timestamps are rejected.
- The complete 30-minute interval must fit one configured working period.
- Starts must be at least one hour ahead.
- Past starts are rejected.
- Clinic wall time is `Africa/Nairobi`, UTC+03:00 year-round.
- API appointment responses use timezone-aware UTC ISO 8601 values.
- Breaks are represented by separate working periods.
- Cancelled appointments remain in history and no longer block availability.
- Rescheduling retains the original patient and doctor.

## Local Development

Prerequisites:

- Python 3.15-compatible environment
- PostgreSQL with `btree_gist` support
- Local `.env` containing development configuration

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Swagger is available at `http://localhost:8000/docs`.

## Environment Configuration

Never commit real credentials.

- `DATABASE_URL`: normal pooled runtime database connection.
- `TEST_DATABASE_URL`: isolated test database.
- `NEON_DATABASE_URL`: optional Neon pooled connection reference.
- `NEON_MIGRATION_DATABASE_URL`: direct Neon connection for Alembic.
- `APP_ENV`: runtime environment.
- `APP_NAME`: application label.

The Neon restricted `clinic_app` role is the intended runtime role. Migrations should
use an approved direct migration connection, with privileged access kept separate.

## Testing

Create and migrate `clinic_booking_test`, then run:

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

The suite covers Pydantic validation, HTTP contracts, timezone boundaries, availability,
cancellation, rescheduling, database constraints, concurrent duplicate bookings,
seed repeatability, and OpenAPI availability.

Current verified result in this local environment: **31 tests passed, 93% coverage**.
Live production tests were not run from this audit.

## Performance and Reliability

- Availability loads working periods and active intervals in a bounded number of queries,
  then filters generated slots in memory.
- Patient appointments use SQLAlchemy `joinedload` for doctor summaries.
- Patient retrieval supports bounded pagination and ascending start-time sorting.
- SQLAlchemy uses pre-ping and conservative pool limits.
- Sessions close correctly and failed database operations trigger rollback.
- HTTP requests emit structured duration and correlation-ID information.
- Database query duration events are logged without SQL text or patient data.

No endpoint benchmark or p95 result is claimed unless measured in the project environment.

## Deployment and CI/CD

GitHub Actions validates pull requests and pushes to `main`, applies migrations to an
isolated PostgreSQL test database, runs tests, and publishes coverage. The push workflow
can invoke the protected `RENDER_DEPLOY_HOOK` repository secret after checks pass.

Render runs:

```text
build: pip install -r requirements.txt
pre-deploy: alembic upgrade head
start: uvicorn app.main:app --host 0.0.0.0 --port $PORT
health check: /health
```

Render uses the pooled Neon runtime connection. Alembic uses the direct migration
connection. Production records must not be modified during local validation.

## Known Limitations

- Authentication and authorization are not implemented.
- Public patient appointment retrieval is not suitable for real patient data.
- Use only synthetic demonstration records.
- Render Free and Neon Free tiers may introduce cold starts or idle wake-up delays.
- No benchmark is included unless measured against a representative environment.
- Automatic Render deployment and GitHub Actions deployment should not both trigger
  the same release without an explicit ownership decision.

## AI Usage Reflection

This project used GitHub Copilot and ChatGPT for architecture review, implementation,
documentation, testing, and deployment preparation. All generated changes were reviewed
through source inspection and automated tests.

See [docs/ai-reflection.md](docs/ai-reflection.md).

## Future Improvements

Proposed enhancements only:

- Authentication and patient/doctor authorization.
- Rate limiting.
- User-facing frontend.
- Production metrics and tracing.
- Larger-table query-plan monitoring.
- Paginated response metadata instead of a bare list, if an API contract change is approved.
