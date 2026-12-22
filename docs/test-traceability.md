# Test Traceability Matrix

This matrix reflects tests executed against `clinic_booking_test`.

| Area | Requirement | Executed Test(s) | Result |
|---|---|---|---|
| Booking | Successful booking | `test_successful_booking_and_availability` | PASS |
| Booking | Unknown doctor | `test_inactive_doctor_and_unknown_doctor` | PASS |
| Booking | Unknown patient | `test_unknown_patient_booking` | PASS |
| Booking | Inactive doctor | `test_inactive_doctor_and_unknown_doctor` | PASS |
| Booking | Past and less-than-one-hour | `test_past_and_less_than_one_hour_rejected` | PASS |
| Booking | Exactly one hour | `test_exactly_one_hour_boundary_is_accepted` | PASS |
| Booking | Naive timestamp rejected | `test_naive_timestamp_is_rejected` | PASS |
| Booking | Invalid alignment and break | `test_invalid_alignment_and_break` | PASS |
| Booking | Duplicate exact-start conflict | `test_duplicate_booking_returns_409` | PASS |
| Booking | HTTP concurrent duplicate | `test_http_concurrent_duplicate_booking` | PASS |
| Availability | Cancelled slot release | `test_cancelled_booking_does_not_block_availability` | PASS |
| Availability | Break and past slot filtering | `test_availability_excludes_break_and_past_slots` | PASS |
| Availability | Existing active booking exclusion | `test_existing_active_booking_is_excluded` | PASS |
| Availability | Invalid date and inactive doctor | `test_availability_invalid_date_and_inactive_doctor` | PASS |
| Availability | Bounded database queries | `test_availability_uses_bounded_database_queries` | PASS |
| Cancellation | Missing appointment | `test_missing_and_empty_cancellation` | PASS |
| Cancellation | Empty reason | `test_missing_and_empty_cancellation` | PASS |
| Cancellation | Repeated cancellation | `test_cancellation_and_reschedule` | PASS |
| Cancellation | Duplicate cancelled state | `test_already_cancelled_cannot_reschedule` | PASS |
| Rescheduling | Successful rescheduling | `test_successful_reschedule_preserves_identity` | PASS |
| Rescheduling | Conflict preserves both appointments | `test_reschedule_conflict_preserves_both_appointments` | PASS |
| Rescheduling | Cancelled appointment rejected | `test_already_cancelled_cannot_reschedule` | PASS |
| Rescheduling | Atomic cancellation/reschedule behavior | `test_cancellation_and_reschedule` | PASS |
| Patient | Upcoming sorting and cancelled exclusion | `test_patient_appointments_sorted_and_cancelled_excluded` | PASS |
| Patient | Unknown patient | `test_unknown_patient` | PASS |
| Patient | Joined doctor loading and pagination | `test_patient_appointments_support_pagination_and_doctor_join` | PASS |
| Constraints | Exact duration | `test_exact_duration_constraint` | PASS |
| Constraints | Overlapping active appointments | `test_overlapping_active_appointments_are_rejected` | PASS |
| Constraints | Adjacent active appointments | `test_adjacent_active_appointments_are_allowed` | PASS |
| Constraints | Concurrent duplicate inserts | `test_simultaneous_duplicate_inserts_have_one_winner` | PASS |
| Seed | Repeatability and synthetic records | `test_seed_is_repeatable` | PASS |
| API docs | Swagger and OpenAPI availability | `test_swagger_and_openapi_are_available` | PASS |
| API docs | Metadata, tags, and ReDoc | `test_redoc_and_openapi_metadata` | PASS |
| Availability | Bounded query count | `test_availability_uses_bounded_database_queries` | PASS |
| Patient | Joined doctor loading and pagination | `test_patient_appointments_support_pagination_and_doctor_join` | PASS |
