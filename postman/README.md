# Savannah Clinic Postman Collection

This collection performs synthetic lifecycle tests against the public API. It does
not contain database credentials or deployment hooks.

## Import

1. Import `Savannah_Clinic_Booking_API.postman_collection.json`.
2. Import `Savannah_Clinic_Booking_Environment.postman_environment.json`.
3. Select the **Savannah Clinic Booking - Production** environment.

## Configure synthetic test data

Set:

- `baseUrl`: the deployed API base URL.
- `doctorId`: UUID of an active synthetic doctor.
- `patientId`: UUID of an existing synthetic patient.
- `testDate`: a future Nairobi calendar date in `YYYY-MM-DD`.

The configured doctor and patient records must already exist in the target database.
The repository seed script creates synthetic records only outside production. Do not
use real patient names, emails, phone numbers, or medical information.

## Lifecycle execution order

Run folders from top to bottom:

1. Health and readiness.
2. Availability. The collection requires at least three suitable 30-minute slots.
3. Create Appointment A.
4. Create Appointment B in a separate slot.
5. Confirm the duplicate and invalid request cases.
6. Verify both appointments remain active.
7. Attempt to reschedule A into B's occupied slot and verify HTTP 409.
8. Verify A retained its original start/end and B remained unchanged.
9. Reschedule A successfully into the third available slot and verify identity and duration.
10. Cancel A.
11. Repeat cancellation and verify HTTP 409.
12. Reschedule the cancelled A and verify HTTP 409.
13. Verify cancelled A is absent from active upcoming patient results.

Do not move "reschedule cancelled appointment" before the successful cancellation step.

## Captured variables

The availability response populates:

- `bookingStartTime`: Appointment A's slot.
- `occupiedSlotStartTime`: Appointment B's occupied slot.
- `replacementStartTime`: A genuinely available third slot.

Booking responses populate:

- `appointmentId`: Appointment A.
- `appointmentBId`: Appointment B.
- `originalAppointmentStart` and `originalAppointmentEnd`: used to verify atomicity.
- `cancelledStatus`: set after successful cancellation.

## Expected status codes

- `200`: health, readiness, availability, patient retrieval, cancellation, rescheduling.
- `201`: successful booking.
- `404`: missing doctor, patient, or appointment.
- `409`: conflict or invalid appointment state.
- `422`: naive timestamp or other request/business-rule violation.
- `503`: database unavailable in readiness.

Application errors use:

```json
{"detail": "Human-readable message", "code": "stable_error_code"}
```

## Running the collection

You can run each request manually or use Postman Collection Runner and execute folders
in the listed order. Clear stale `appointmentId`, `appointmentBId`, and booking-time
variables before a rerun if needed.

Availability fail clearly when fewer than three slots are returned. This is a missing
test-data/precondition failure, not an application failure. A 409 or 422 from a booking
request should be interpreted from the response `code` and `detail`.

## Production safety

Successful booking tests create persistent appointment records. Cancellation changes
appointment status and preserves appointment history; it does not delete records.

Do not use real patient data. Do not run this collection against production unless you
accept creation of synthetic appointment history and have reviewed the target UUIDs.
There is no destructive cleanup operation in the collection.
