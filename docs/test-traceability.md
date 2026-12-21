# Test Traceability Matrix

This matrix reflects tests executed against `clinic_booking_test`.

| Area | Requirement | Executed Test(s) | Result |
|---|---|---|---|
| Booking | Successful booking | `test_successful_booking_and_availability` | PASS |
| Booking | Unknown doctor/patient | `test_inactive_doctor_and_unknown_doctor`, `test_unknown_patient_booking` | PASS |
| Booking | Inactive doctor | `test_inactive_doctor_and_unknown_doctor` | PASS |
| Booking | Past/less-than-one-hour | `test_past_and_less_than_one_hour_rejected` | PASS |
| Booking | Exactly one hour | `test_exactly_one_hour_boundary_is_accepted` | PASS |
| Booking | Naive timestamp | `test_naive_timestamp_is_normalized` | PASS |
| Booking | Alignment and break | `test_invalid_alignment_and_break` | PASS |
| Booking | Duplicate/overlap/adjacent | `test_duplicate_booking_returns_409`, constraint tests | PASS |
| Booking | HTTP concurrency | `test_http_concurrent_duplicate_booking` | PASS |
| Availability | Generation and active exclusion | availability tests | PASS |
| Availability | Cancelled slot release | `test_cancelled_booking_does_not_block_availability` | PASS |
| Availability | Breaks and invalid state | break, invalid-date, inactive-doctor tests | PASS |
| Cancellation | Success, missing, empty, duplicate | cancellation tests | PASS |
| Rescheduling | Success and conflict | rescheduling and atomicity tests | PASS |
| Rescheduling | Cancelled appointment | `test_already_cancelled_cannot_reschedule` | PASS |
| Patient | Upcoming and sorting | `test_patient_appointments_sorted_and_cancelled_excluded` | PASS |
| Patient | Unknown patient | `test_unknown_patient` | PASS |
| Constraints | Duration, overlap, adjacent, concurrency | constraint tests | PASS |
| Seed | Repeatability and synthetic records | `test_seed_is_repeatable` | PASS |
| API docs | Swagger and OpenAPI | Swagger tests | PASS |
