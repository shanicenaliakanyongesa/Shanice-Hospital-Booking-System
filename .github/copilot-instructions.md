# Copilot Instructions – Clinic Appointment Booking System

## Architecture

- Keep routes thin. Put HTTP concerns in `api/routes` and business rules in `services`.
- Keep Pydantic schemas separate from SQLAlchemy models.
- Put database engine/session management in `db`.
- Put settings and shared constants in `core`.
- Avoid application logic in `main.py`.
- Do not store generated 30-minute availability slots as permanent records.
- Preserve modular boundaries and update tests with implementation changes.

## Python and API Standards

- Use Python 3.15-compatible, idiomatic Python.
- Use FastAPI, Pydantic, SQLAlchemy 2.x, Psycopg 3, Alembic, and Pytest.
- Use type hints for public functions and SQLAlchemy mapped attributes.
- Use timezone-aware `datetime` values for all appointment timestamps.
- Return ISO 8601 strings with timezone information.
- Use dependency injection for database sessions and configuration.
- Keep route functions focused on validation, dependency invocation, and response mapping.

## Naming Conventions

- Python modules and functions use `snake_case`.
- Classes use `PascalCase`.
- Constants use `UPPER_SNAKE_CASE`.
- SQL table names use plural snake case.
- URL path parameters use resource IDs, for example `doctor_id` and `appointment_id`.
- Pydantic DTO names should describe purpose, such as `AppointmentCreateRequest`.

## Database Safety

- Never hard-code passwords or connection strings.
- Read configuration through environment variables.
- Use timezone-aware PostgreSQL timestamps and UTC storage.
- Every foreign key must have an explicit relationship and delete strategy.
- Never alter or delete existing database data outside explicitly approved migrations.
- Use transactions for booking, cancellation, and rescheduling.
- Lock or validate consistently to prevent concurrent active appointments.
- Do not rely only on application availability checks.
- Preserve a partial unique index equivalent to a unique active `(doctor_id, start_time)` constraint.
- Protect active overlapping intervals with a PostgreSQL exclusion constraint using `btree_gist`, `TSTZRANGE`, or an equivalent GiST range representation with `&&` and doctor equality; use half-open `[start_time, end_time)` intervals.
- Map PostgreSQL unique/exclusion constraint violations to HTTP 409.
- Keep all database interval values timezone-aware; compare clinic-local scheduling in Africa/Nairobi before UTC storage.
- Apply ON DELETE CASCADE only from doctors to working hours. Use ON DELETE RESTRICT for doctor-to-appointments and patient-to-appointments.
- Use Alembic for schema changes.
- Do not generate application tables or migrations until implementation approval.

## API and Query Conventions

- Keep FastAPI route functions thin and place business rules in services.
- Document endpoint summaries, descriptions, parameters, examples, success responses,
  and only the 404/409/422 errors that the implementation can return.
- Normalize application and request-validation failures to
  `{"detail": "Human-readable message", "code": "stable_error_code"}`.
- Do not store generated 30-minute availability slots.
- Availability reads doctor periods and active intervals in a small bounded number of
  queries, then filters candidates in memory.
- Use `joinedload` for doctor summaries returned with patient appointments.
- Preserve patient appointment ascending order and exclude cancelled and past rows.
- Pagination is optional and must preserve existing list responses:
  default limit `100`, maximum `500`, default offset `0`.
- Use conservative Neon pool settings, `pool_pre_ping`, short transactions, and explicit
  rollback for failed sessions.
- Do not log SQL text, credentials, patient personal data, or authorization secrets.

## Error Handling

- Use FastAPI `HTTPException` or documented application exceptions mapped centrally.
- Use 404 for missing doctors, patients, and appointments.
- Use 409 for duplicate or overlapping bookings and invalid appointment states, including rescheduling a cancelled appointment.
- Use 422 for invalid appointment slots and business-rule violations.
- Return every application error in `{"detail": "Human-readable message", "code": "stable_error_code"}`.
- Normalize FastAPI/Pydantic request-validation errors into the same envelope with stable codes.
- Use 201 only for successful booking; use 200 for availability, cancellation, rescheduling, and patient appointment retrieval.
- Never expose stack traces, SQL text containing secrets, or database credentials.

## Testing

- Use pytest and HTTPX.
- Add tests for all booking, cancellation, rescheduling, and availability rules.
- Test timezone boundaries and daylight-saving-safe UTC conversion.
- Test that cancelled appointments release availability.
- Test that concurrent duplicate bookings cannot both succeed.
- Test that failed rescheduling preserves the original appointment.
- Test database constraints, not only route-level validation.
- Test the exact-start partial unique index and overlapping exclusion constraint under concurrent operations.
- Test fixed `:00` and `:30` alignment, complete-period fit, breaks, and working-period validation.
- Test seed data repeatability and synthetic-only data.
- Keep tests isolated and avoid persistent cross-test state.

## Security

- Treat `.env` and credentials as secrets.
- Keep `.env.example` free of real credentials.
- Validate all external input through Pydantic.
- Avoid raw SQL except for intentional, parameterized administrative operations.
- Do not log passwords, connection URLs, or authorization secrets.
- Authentication is outside the current scope and must not be silently invented.
- Only synthetic patient information may be used in public demonstrations.
- Do not present the assessment API as suitable for real patient or medical data without authentication and authorization.
- Do not expose patient appointment retrieval without future access control.

## Change Discipline

- Do not implement application code, database tables, or dependencies during documentation-only tasks.
- Make surgical changes and preserve existing project files.
- Do not initialize repositories, change remotes, or install software without approval.
- Update directly related documentation when behavior or contracts change.
- State assumptions and unresolved requirements rather than guessing.

