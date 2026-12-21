# Clinic Appointment Booking System – System Design

## 1. Scope and Assumptions

The assessment requires a REST API, not a frontend. Authentication is outside the stated scope. The clinic's operational timezone is `Africa/Nairobi`.

Additional assumptions:

- Doctor and patient records are created through administrative/import processes outside the four required appointment endpoints.
- A patient can be identified by `patient_id` in the appointment request.
- A booking conflict includes an existing active appointment at the exact doctor/start-time pair.
- A rescheduling request contains a new appointment start time.
- API responses return UTC timezone-aware ISO 8601 timestamps. If requested in clinic-local terms, the API explicitly documents the input date as a Nairobi calendar date.
- Working periods may overlap only within a doctor's configuration, but the implementation will reject overlapping periods for the same doctor and weekday.
- Public endpoints do not enforce authentication in the assessment implementation, but should have authorization hooks in a later phase.

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    DOCTOR ||--o{ DOCTOR_WORKING_HOURS : has
    DOCTOR ||--o{ APPOINTMENT : receives
    PATIENT ||--o{ APPOINTMENT : makes

    DOCTOR {
        uuid id PK
        varchar full_name
        varchar specialty
        varchar email UK
        boolean is_active
        timestamptz created_at
    }

    PATIENT {
        uuid id PK
        varchar full_name
        varchar email UK
        varchar phone_number
        timestamptz created_at
    }

    DOCTOR_WORKING_HOURS {
        uuid id PK
        uuid doctor_id FK
        smallint day_of_week
        time start_time
        time end_time
    }

    APPOINTMENT {
        uuid id PK
        uuid patient_id FK
        uuid doctor_id FK
        timestamptz start_time
        timestamptz end_time
        varchar status
        varchar cancellation_reason
        timestamptz cancelled_at
        timestamptz created_at
        timestamptz updated_at
    }
```

## 3. Entities and Constraints

### Doctor

- `id`: UUID primary key.
- `full_name`: required, non-empty.
- `specialty`: required.
- `email`: required, unique.
- `is_active`: active doctors are eligible for availability and booking.
- `created_at`: UTC-aware timestamp.

### Patient

- `id`: UUID primary key.
- `full_name`: required.
- `email`: required, unique.
- `phone_number`: required; stored in a consistent normalized format.
- `created_at`: UTC-aware timestamp.

### Doctor Working Hours

- `id`: UUID primary key.
- `doctor_id`: foreign key with cascade for schedule records only.
- `day_of_week`: integer 0–6, with 0 defined as Monday for unambiguous application and database usage.
- `start_time` and `end_time`: clinic-local wall-clock times without timezone.
- Multiple periods are allowed per weekday, enabling lunch breaks.
- All configured period boundaries must use Africa/Nairobi wall-clock minutes of `:00` or `:30`.
- Overlapping periods are rejected during configuration.
- Invalid periods with `end_time <= start_time` are rejected.
- Periods shorter than 30 minutes are rejected rather than used to generate partial slots.
- A working period is only valid if all generated 30-minute starts remain entirely inside it.

Check constraints:

- `end_time > start_time`
- `day_of_week BETWEEN 0 AND 6`
- no overlapping periods for the same doctor and weekday (rejected during configuration)

### Appointment

- `id`: UUID primary key.
- `patient_id` and `doctor_id`: foreign keys.
- `start_time` and `end_time`: UTC-aware PostgreSQL `TIMESTAMPTZ`.
- `status`: `active` or `cancelled`; kept separate from other terminal states.
- `cancellation_reason`: required for a cancelled appointment.
- `cancelled_at`, `created_at`, `updated_at`: UTC-aware timestamps.

Check constraints:

- `end_time = start_time + 30 minutes`
- `end_time > start_time`
- cancellation reason required only when status is cancelled
- cancelled appointments must have `cancelled_at`

Indexes:

- `(doctor_id, start_time)` for doctor calendars.
- `(patient_id, start_time)` for patient appointment history.
- `(status, start_time)` for active/upcoming queries.
- partial unique index:

```sql
CREATE UNIQUE INDEX uq_active_appointment_doctor_start
ON appointments (doctor_id, start_time)
WHERE status = 'active';
```

The partial index is the final database guard. An application availability query alone has race, stale-cache, and isolation-window problems: two transactions can observe a free slot and insert concurrently. The unique index makes one active row win and rejects the second with a 409 conflict.

Active appointments also require overlapping-interval protection using a PostgreSQL exclusion constraint. The migration must enable the `btree_gist` extension and store a UTC-aware half-open range:

```sql
ALTER TABLE appointments
ADD CONSTRAINT uq_active_appointment_no_overlap
EXCLUDE USING gist (
    doctor_id WITH =,
    tstzrange(start_time, end_time, '[)') WITH &&
)
WHERE (status = 'active');
```

PostgreSQL GiST support is required for both the range type and the doctor equality key. `tstzrange` uses `[start_time, end_time)` semantics, so adjacent 30-minute appointments do not overlap. The migration must add `btree_gist`, add the range/exclusion constraint, and verify existing active rows do not overlap before applying it. A provider-managed PostgreSQL migration should also ensure privileges permit extension creation or require an approved administrator migration.

Unique or exclusion constraint violations are caught by the service and mapped to HTTP 409. The application must not expose the PostgreSQL constraint name or internal SQL to clients.

### Foreign-key deletion behavior

- `doctor_working_hours.doctor_id` -> `doctors.id`: `ON DELETE CASCADE`, because a deleted doctor should remove only its schedule periods.
- `appointments.doctor_id` -> `doctors.id`: `ON DELETE RESTRICT`, preserving appointment history and preventing deletion of a doctor with appointments.
- `appointments.patient_id` -> `patients.id`: `ON DELETE RESTRICT`, preventing deletion of a patient with appointment history.

Administrative lifecycle operations must deactivate doctors and patients instead of deleting records when either has related appointments.

## 4. Application Architecture

```mermaid
flowchart LR
    Client[HTTP Client] --> Routes[FastAPI Routes]
    Routes --> Schemas[Pydantic Schemas]
    Schemas --> Services[Appointment Services]
    Services --> Models[SQLAlchemy Models]
    Models --> DB[(PostgreSQL)]
    Services --> TZ[Timezone Utilities]
    Core[Core Settings] --> DB
    Core --> Services
```

Implementation modules:

- `app/main.py`: application factory and middleware.
- `app/api/routes`: FastAPI routes.
- `app/schemas`: Pydantic input/output models.
- `app/services`: availability and appointment business logic.
- `app/models`: SQLAlchemy entities.
- `app/db`: session, engine, base class, and transaction helpers.
- `app/core`: settings and timezone utilities.
- `tests`: unit, service, and HTTP integration tests.

## 5. Timezone Handling

- Clinic timezone: `Africa/Nairobi`, UTC+03:00 year-round.
- Doctor working-period wall times are timezone-free local times.
- Request appointment dates use ISO `YYYY-MM-DD` and represent Nairobi calendar dates.
- Booking start values may be accepted as ISO 8601 strings; they must include timezone information. The service converts them to UTC before storage.
- PostgreSQL stores instants in `TIMESTAMPTZ`, and SQLAlchemy uses timezone-aware UTC values.
- Responses return UTC ISO 8601 strings with `Z` or `+00:00`.
- The Nairobi date boundary is converted to UTC at `00:00 Africa/Nairobi` and exclusive end at the next Nairobi midnight.
- No naive `datetime` is used for appointments or comparisons.
- DST is not a clinic-wall-time concern because Nairobi has no DST.

## Slot Generation Convention

All clinic-local slots begin exactly at `:00` or `:30`. The availability generator:

1. Converts the requested Nairobi calendar date to UTC boundaries.
2. Loads all configured periods for that weekday.
3. Rejects invalid or overlapping configuration during configuration.
4. Starts each period at its first `:00` or `:30` boundary.
5. Generates only slots where `start_time + 30 minutes <= period_end_time`.
6. Excludes slots in breaks, outside working periods, in the past, or less than one hour ahead.

The booking validator applies the same boundary conversion and complete-period-fit check. It must never accept a start that differs from `:00` or `:30`, or an appointment that spans a working-period boundary or break.

## 6. Booking Workflow

```mermaid
sequenceDiagram
    participant C as Client
    participant R as FastAPI Route
    participant S as Appointment Service
    participant DB as PostgreSQL

    C->>R: POST /appointments
    R->>S: validate request
    S->>S: timezone and business validation
    S->>DB: begin transaction
    S->>DB: verify doctor/patient and active schedule
    S->>DB: availability query
    S->>DB: insert active appointment
    DB-->>S: success or unique conflict
    S-->>R: appointment or conflict
    R-->>C: 201 or 409/422
```

Validation order:

1. Parse and validate the request.
2. Confirm patient and doctor exist and doctor is active.
3. Confirm the request is timezone-aware.
4. Convert to UTC and derive the Nairobi-local date and wall time.
5. Reject past starts and starts less than one hour away.
6. Align start to a 30-minute boundary.
7. Confirm a 30-minute window is inside one working period.
8. Check for an active appointment.
9. Insert in a transaction protected by the partial unique index.

## 7. Rescheduling Workflow

Rescheduling changes only `new_start_time`. The original patient and doctor remain unchanged; the request contains no patient or doctor field.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as FastAPI Route
    participant S as Appointment Service
    participant DB as PostgreSQL

    C->>R: PATCH /appointments/{id}/reschedule
    R->>S: load appointment
    S->>DB: begin transaction
    S->>DB: lock appointment
    S->>S: validate active status and new slot
    alt invalid or conflict
        S->>DB: rollback
        S-->>C: 422 or 409
    else valid
        S->>DB: update start/end only
        DB-->>S: success
        S->>DB: commit
        S-->>C: 200 updated appointment
    end
```

The original is changed only after the replacement passes all validation. The transaction rolls back on failure, preserving the original appointment and slot. Cancellation and duplicate active-index checks apply to the replacement.

## 8. Cancellation Workflow

1. Begin a transaction.
2. Lock the appointment row.
3. Return 404 if absent.
4. Return 409 if already cancelled.
5. Require a non-empty cancellation reason.
6. Set status to `cancelled`, store the UTC cancellation timestamp and reason.
7. Commit; the partial unique index no longer considers it active, releasing the slot.

## 9. Concurrency Handling

All booking operations use short transactions, the partial unique index, and the overlapping-interval exclusion constraint. Booking rows are not generated in advance. For rescheduling, the appointment row is locked and replacement validation occurs under the transaction.

The partial unique index rejects duplicate exact starts. The exclusion constraint rejects overlapping intervals for the same doctor, using half-open `[start_time, end_time)` ranges. A uniqueness, exclusion, or GiST constraint violation is translated to HTTP 409.

For fairness and integrity, the system uses:

- PostgreSQL transaction isolation appropriate to the operation.
- row locking for existing appointment updates.
- a final unique constraint for simultaneous inserts.
- constraint errors rather than pre-insert sleep/retry loops.

An application retry may be considered if a transient database error occurs, but it must never bypass business validation or change the requested operation.

## 10. API Specifications

All responses use JSON and UTC ISO 8601 timestamps.

### POST `/appointments`

Request:

```json
{
  "patient_id": "uuid",
  "doctor_id": "uuid",
  "start_time": "2026-12-22T09:00:00+03:00"
}
```

Success: `201 Created`

```json
{
  "id": "uuid",
  "patient_id": "uuid",
  "doctor_id": "uuid",
  "start_time": "2026-12-22T06:00:00Z",
  "end_time": "2026-12-22T06:30:00Z",
  "status": "active",
  "created_at": "UTC ISO 8601",
  "updated_at": "UTC ISO 8601"
}
```

Failures:

- `404`: doctor or patient not found.
- `422`: naive timestamp, invalid interval, past start, less than one hour away, or outside working hours.
- `409`: active appointment already exists for the slot.

### GET `/doctors/{doctor_id}/availability`

Query:

- `date=YYYY-MM-DD`

Success: `200 OK`

```json
{
  "doctor_id": "uuid",
  "date": "2026-12-22",
  "timezone": "Africa/Nairobi",
  "available_slots": [
    {
      "start_time": "2026-12-22T06:00:00Z",
      "end_time": "2026-12-22T06:30:00Z"
    }
  ]
}
```

Failures:

- `404`: doctor not found.
- `422`: invalid or past date format.

Past and less-than-one-hour slots are excluded from availability.

### PATCH `/appointments/{appointment_id}/cancel`

Request:

```json
{
  "reason": "Patient is unable to attend"
}
```

Success: `200 OK`, with status `cancelled`, UTC cancellation timestamp, and reason.

Failures:

- `404`: appointment not found.
- `409`: appointment is already cancelled.
- `422`: missing or empty reason.

### PATCH `/appointments/{appointment_id}/reschedule`

Request:

```json
{
  "new_start_time": "2026-12-22T10:00:00+03:00"
}
```

Success: `200 OK` with the updated appointment.

Failures:

- `404`: appointment not found.
- `409`: replacement slot conflict or concurrent cancellation/update.
- `409`: replacement slot conflicts or the appointment is already cancelled.
- `422`: invalid `new_start_time`, past start, less-than-one-hour start, invalid interval, or outside working hours.

### GET `/patients/{patient_id}/appointments`

Success: `200 OK`, an array of upcoming active appointments sorted by UTC start time ascending.

Failures:

- `404`: patient not found.

Optional query parameters may later support status or pagination, but they are not required by the assessment.

## 11. Error Contract

Error responses use:

```json
{
  "detail": "Human-readable explanation",
  "code": "stable_error_code"
}
```

FastAPI/Pydantic request-validation errors are normalized to this envelope. The detail summarizes the validation failure, and a stable code such as `request_validation_error` identifies it. Raw Pydantic field lists are not returned as the top-level response.

Status codes are standardized:

- `404`: requested resource does not exist.
- `409`: booking conflict, overlapping appointment, or invalid appointment state such as rescheduling a cancelled appointment.
- `422`: malformed or invalid request values and scheduling-rule violations.
- `201`: successful booking.
- `200`: successful availability, cancellation, rescheduling, and patient appointment retrieval.

## 12. Security and Production Considerations

- Store secrets in environment variables.
- Keep `.env` outside Git.
- Authentication and authorization are outside the assessment implementation scope and are not implemented as public endpoints.
- Public demonstration content must use synthetic patient information only.
- The application is not suitable for storing real patient or medical information without authentication and authorization.
- Patient appointment retrieval requires additional access control before production use.
- Rate-limit public booking endpoints before production use.
- Use structured logs, avoiding credentials and unnecessary personal data.
- Add database statement/connection limits appropriate to Render deployment.
- Configure CORS narrowly for the final frontend origin, if one is added.

## 13. Deployment and Migration Design

- Alembic migrations run before application startup in a controlled deployment job.
- The application uses `DATABASE_URL` from environment variables.
- The deployment database is backed up before destructive migrations.
- CI runs migrations in an isolated test database before tests where practical.
- GitHub Actions tests pull requests; merging to `main` triggers Render deployment.

## 14. Trade-offs and Deferred Decisions

- Authentication is deferred because it is not required in the assessment.
- Working-period overlap constraints are documented and validated in service logic; final enforcement may use PostgreSQL exclusion constraints.
- Email and phone uniqueness are assumed appropriate for patient records.
- Soft cancellation is chosen so slots are released while audit history remains.
- Availability does not create slot records, keeping schedule rules authoritative.
- UTC API responses are preferred to minimize timezone ambiguity; clinic-local query dates are explicit.

## 15. Development Seed Data

The development-only seed strategy creates:

- five doctors with synthetic names, specialties, and example email addresses;
- sample working periods for weekdays, with breaks represented by separate periods;
- synthetic patient records that contain no real personal information.

Seeds use stable synthetic identifiers or unique natural keys and database upserts. They may run repeatedly without duplicate doctors, patients, or working-period rows. The seed routine is excluded from production startup and remains a separate development script or migration phase.

