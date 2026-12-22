# Clinic Appointment Booking System - System Design

## 1. Scope

The Savannah Clinic API provides booking, availability, cancellation, rescheduling,
and patient appointment retrieval for synthetic clinic data. Authentication and
authorization are outside the implemented scope.

## 2. Architecture

```mermaid
flowchart LR
    Client --> Router[FastAPI Routers]
    Router --> Schema[Pydantic DTOs]
    Schema --> Service[Appointment Services]
    Service --> ORM[SQLAlchemy Models]
    ORM --> Neon[(Neon PostgreSQL)]
    Settings[Core Settings] --> Service
    Settings --> ORM
```

Responsibilities:

- Routes validate HTTP input and invoke services.
- Schemas define request/response fields.
- Services implement timezone and appointment rules.
- SQLAlchemy models map PostgreSQL entities.
- Core settings provide database configuration and timezone constants.
- Database constraints enforce concurrency and interval integrity.

## 3. Entity Relationship Diagram

```mermaid
erDiagram
    DOCTORS ||--o{ DOCTOR_WORKING_HOURS : has
    DOCTORS ||--o{ APPOINTMENTS : receives
    PATIENTS ||--o{ APPOINTMENTS : makes

    DOCTORS {
        uuid id PK
        varchar_200 full_name
        varchar_200 specialty
        varchar_320 email UK
        boolean is_active
        timestamptz created_at
    }

    PATIENTS {
        uuid id PK
        varchar_200 full_name
        varchar_320 email UK
        varchar_40 phone_number
        timestamptz created_at
    }

    DOCTOR_WORKING_HOURS {
        uuid id PK
        uuid doctor_id FK
        smallint day_of_week
        time start_time
        time end_time
    }

    APPOINTMENTS {
        uuid id PK
        uuid patient_id FK
        uuid doctor_id FK
        timestamptz start_time
        timestamptz end_time
        varchar_20 status
        varchar_500 cancellation_reason
        timestamptz cancelled_at
        timestamptz created_at
        timestamptz updated_at
    }
```

## 4. Entities and Constraints

### Doctors

Doctors contain an identity, display name, specialty, unique email, active state,
and creation timestamp. Availability and booking require an active doctor.

### Patients

Patient records contain synthetic identity, name, email, phone, and creation fields.
The API does not expose patient personal fields in appointment summaries.

### Working hours

Working periods use timezone-free wall-clock `TIME` values and weekday 0 through 6,
where 0 is Monday. Period boundaries use `:00` or `:30`.

Doctor working hours use `ON DELETE CASCADE`.

### Appointments

Appointments use UTC-aware PostgreSQL `TIMESTAMPTZ` intervals. Status is either
`active` or `cancelled`.

Database constraints include:

- `end_time > start_time`
- exact 30-minute duration
- valid active/cancelled status
- cancellation details consistent with status
- partial unique active `(doctor_id, start_time)`
- GiST overlap protection for active appointments

Doctor and patient appointment foreign keys use `ON DELETE RESTRICT`.

## 5. Concurrency Protection

The partial unique index prevents exact-start duplicate active appointments:

```sql
CREATE UNIQUE INDEX uq_active_appointment_doctor_start
ON appointments (doctor_id, start_time)
WHERE status = 'active';
```

The GiST exclusion constraint prevents overlapping active intervals:

```sql
ALTER TABLE appointments
ADD CONSTRAINT uq_active_appointment_no_overlap
EXCLUDE USING gist (
    doctor_id WITH =,
    tstzrange(start_time, end_time, '[)') WITH &&
)
WHERE (status = 'active');
```

Unique or exclusion violations are translated to HTTP `409`. Cancellation changes
status to `cancelled`, so the partial index no longer protects that old interval.

## 6. Timezone Handling

- Clinic timezone: `Africa/Nairobi`
- No daylight-saving adjustment exists for Nairobi.
- Availability `date` values are Nairobi calendar dates.
- Booking and rescheduling timestamps must include timezone information.
- UTC is used for comparisons and database storage.
- API timestamps are timezone-aware ISO 8601 values.

## 7. Slot Rules

Candidate slots begin at clinic-local `:00` or `:30`. A 30-minute interval must fit
inside one configured period and must not overlap a break or another working period.

Availability excludes:

- Past starts
- Starts less than one hour ahead
- Inactive doctor state
- Active overlapping appointments
- Times outside or only partially inside a working period

## 8. Booking Lifecycle

```mermaid
sequenceDiagram
    participant C as Client
    participant R as FastAPI Route
    participant S as Appointment Service
    participant DB as PostgreSQL

    C->>R: POST /appointments
    R->>S: Create request
    S->>DB: Load patient and doctor
    S->>S: Validate timezone and slot
    S->>DB: Load working periods and conflicts
    S->>DB: Insert active appointment
    DB-->>S: Success or constraint conflict
    S-->>R: Appointment or 409/422/404
    R-->>C: HTTP JSON response
```

Booking uses a short transaction and database constraint enforcement. Integrity
violations roll back and return `409`.

## 9. Cancellation Lifecycle

```mermaid
sequenceDiagram
    participant C as Client
    participant R as FastAPI Route
    participant S as Appointment Service
    participant DB as PostgreSQL

    C->>R: PATCH cancel
    R->>S: Cancel request
    S->>DB: Lock appointment row
    S->>DB: Verify active state
    S->>DB: Update status and reason
    DB-->>S: Success or integrity failure
    S-->>R: Cancelled appointment
    R-->>C: 200 or 404/409/422
```

## 10. Rescheduling Lifecycle

```mermaid
sequenceDiagram
    participant C as Client
    participant R as FastAPI Route
    participant S as Appointment Service
    participant DB as PostgreSQL

    C->>R: PATCH reschedule
    R->>S: New start time
    S->>DB: Lock original appointment
    S->>S: Reject cancelled state
    S->>S: Validate replacement slot
    S->>DB: Check conflicts
    S->>DB: Update start and end
    DB-->>S: Success or constraint conflict
    S-->>R: Updated or error response
    R-->>C: 200 or 404/409/422
```

The original patient and doctor remain unchanged. Any failed reschedule preserves
the original start and end values.

## 11. API Contracts

| Method | Path | Success |
|---|---|---|
| GET | `/health` | `200` |
| GET | `/health/ready` | `200` or `503` |
| POST | `/appointments` | `201` |
| GET | `/doctors/{doctor_id}/availability` | `200` |
| PATCH | `/appointments/{appointment_id}/cancel` | `200` |
| PATCH | `/appointments/{appointment_id}/reschedule` | `200` |
| GET | `/patients/{patient_id}/appointments` | `200` |

All application errors use:

```json
{"detail": "Human-readable message", "code": "stable_error_code"}
```

FastAPI/Pydantic validation errors are normalized to HTTP `422` with a stable
`request_validation_error` code.

## 12. Query Behavior

Availability loads periods and active intervals without issuing one conflict query
per candidate slot. Patient appointment retrieval uses `joinedload(Appointment.doctor)`
and supports `limit` and `offset`.

The patient endpoint has default limit `100`, maximum limit `500`, and ascending
start-time sorting. Cancelled and past rows are excluded.

## 13. Transaction and Session Behavior

Booking, cancellation, and rescheduling use SQLAlchemy sessions and explicit commits.
Existing appointment mutations lock rows. Integrity failures are mapped to HTTP `409`.
The FastAPI database dependency closes sessions and rolls back on dependency exceptions.

The engine uses pre-ping and conservative pool settings for Render Free/Neon usage.

## 14. Security Decisions

- `.env` is not committed.
- Real credentials are not included in source or documentation.
- Normal runtime traffic uses the restricted application database role.
- Alembic uses a separate direct migration connection.
- Authentication and authorization are intentionally absent.
- Patient appointment retrieval must not be used with real patient data without
  authentication and authorization.

## 15. Trade-offs

- PostgreSQL was retained because its transaction and exclusion constraints provide
  stronger concurrency protection than application-only checks.
- Generated availability slots are not cached or persisted.
- The patient endpoint preserves its existing list response while adding compatible
  optional pagination parameters.
- No speculative schema indexes or benchmarks are claimed without measurement.
