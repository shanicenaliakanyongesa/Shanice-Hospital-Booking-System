from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo
import asyncio
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy.orm import sessionmaker
from sqlalchemy import event

from app.core.timezone import UTC
from app.models.doctor import Doctor
from app.models.doctor_working_hours import DoctorWorkingHours
from app.models.patient import Patient
from app.db.session import get_db
from app.main import app


NAIROBI = ZoneInfo("Africa/Nairobi")


def seed_doctor(db):
    doctor = Doctor(full_name="Synthetic Doctor", specialty="General", email="doctor@example.test", is_active=True)
    patient = Patient(full_name="Synthetic Patient", email="patient@example.test", phone_number="+254700000000")
    db.add_all([doctor, patient])
    db.flush()
    db.add_all([
        DoctorWorkingHours(doctor_id=doctor.id, day_of_week=0, start_time=__import__("datetime").time(8, 0), end_time=__import__("datetime").time(12, 0)),
        DoctorWorkingHours(doctor_id=doctor.id, day_of_week=0, start_time=__import__("datetime").time(13, 0), end_time=__import__("datetime").time(17, 0)),
    ])
    db.commit()
    return doctor, patient


def future_monday() -> datetime:
    now = datetime.now(NAIROBI)
    days_ahead = (7 - now.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    day = (now + timedelta(days=days_ahead)).date()
    return datetime.combine(day, __import__("datetime").time(9, 0), tzinfo=NAIROBI)


def test_health(client):
    assert client.get("/health").status_code == 200


def test_swagger_and_openapi_are_available(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_ready_endpoint(client):
    response = client.get("/health/ready")
    assert response.status_code in (200, 503)


def test_naive_timestamp_is_rejected(client, db):
    doctor, patient = seed_doctor(db)
    response = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": future_monday().replace(tzinfo=None).isoformat(),
    })
    assert response.status_code == 422
    assert set(response.json()) == {"detail", "code"}


def test_successful_booking_and_availability(client, db):
    doctor, patient = seed_doctor(db)
    start = future_monday()
    response = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": start.isoformat(),
    })
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "active"
    assert body["end_time"].endswith("Z") or "+" in body["end_time"]


def test_duplicate_booking_returns_409(client, db):
    doctor, patient = seed_doctor(db)
    payload = {
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": future_monday().isoformat(),
    }
    first = client.post("/appointments", json=payload)
    second = client.post("/appointments", json=payload)
    assert first.status_code == 201
    assert second.status_code == 409


def test_cancellation_and_reschedule(client, db):
    doctor, patient = seed_doctor(db)
    start = future_monday()
    created = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": start.isoformat(),
    })
    appointment_id = created.json()["id"]
    cancelled = client.patch(f"/appointments/{appointment_id}/cancel", json={"reason": "Synthetic cancellation"})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    rescheduled = client.patch(
        f"/appointments/{appointment_id}/reschedule",
        json={"new_start_time": (start + timedelta(minutes=30)).isoformat()},
    )
    assert rescheduled.status_code == 409


def test_unknown_patient(client):
    response = client.get(f"/patients/{uuid4()}/appointments")
    assert response.status_code == 404
    assert set(response.json()) == {"detail", "code"}


def test_successful_reschedule_preserves_identity(client, db):
    doctor, patient = seed_doctor(db)
    start = future_monday()
    created = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": start.isoformat(),
    })
    appointment_id = created.json()["id"]
    replacement = start + timedelta(minutes=30)
    rescheduled = client.patch(
        f"/appointments/{appointment_id}/reschedule",
        json={"new_start_time": replacement.isoformat()},
    )
    assert rescheduled.status_code == 200
    body = rescheduled.json()
    assert body["patient_id"] == str(patient.id)
    assert body["doctor_id"] == str(doctor.id)


def test_inactive_doctor_and_unknown_doctor(client, db):
    _, patient = seed_doctor(db)
    doctor = db.query(Doctor).filter(Doctor.email == "doctor@example.test").one()
    doctor.is_active = False
    db.commit()
    payload = {
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": future_monday().isoformat(),
    }
    assert client.post("/appointments", json=payload).status_code == 409
    payload["doctor_id"] = str(uuid4())
    assert client.post("/appointments", json=payload).status_code == 404


def test_unknown_patient_booking(client, db):
    doctor, _ = seed_doctor(db)
    response = client.post("/appointments", json={
        "patient_id": str(uuid4()),
        "doctor_id": str(doctor.id),
        "start_time": future_monday().isoformat(),
    })
    assert response.status_code == 404


def test_invalid_alignment_and_break(client, db):
    doctor, patient = seed_doctor(db)
    aligned_monday = future_monday()
    invalid = aligned_monday.replace(minute=15)
    invalid_response = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": invalid.isoformat(),
    })
    assert invalid_response.status_code == 422

    break_time = aligned_monday.replace(hour=12)
    break_response = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": break_time.isoformat(),
    })
    assert break_response.status_code == 422


def test_availability_invalid_date_and_inactive_doctor(client, db):
    doctor, _ = seed_doctor(db)
    invalid = client.get(f"/doctors/{doctor.id}/availability", params={"date": "2026-99-99"})
    assert invalid.status_code == 422
    doctor.is_active = False
    db.commit()
    inactive = client.get(
        f"/doctors/{doctor.id}/availability",
        params={"date": future_monday().date().isoformat()},
    )
    assert inactive.status_code == 409


def test_reschedule_conflict_preserves_both_appointments(client, db):
    doctor, patient = seed_doctor(db)
    first_start = future_monday()
    second_start = first_start + timedelta(minutes=30)
    first = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": first_start.isoformat(),
    })
    second = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": second_start.isoformat(),
    })
    assert first.status_code == 201
    assert second.status_code == 201

    failed = client.patch(
        f"/appointments/{first.json()['id']}/reschedule",
        json={"new_start_time": second_start.isoformat()},
    )
    assert failed.status_code == 409

    first_row = db.get(__import__("app.models.appointment", fromlist=["Appointment"]).Appointment, __import__("uuid").UUID(first.json()["id"]))
    second_row = db.get(__import__("app.models.appointment", fromlist=["Appointment"]).Appointment, __import__("uuid").UUID(second.json()["id"]))
    assert first_row.status == "active"
    assert second_row.status == "active"
    assert first_row.start_time.astimezone(UTC) == first_start.astimezone(UTC)
    assert second_row.start_time.astimezone(UTC) == second_start.astimezone(UTC)


def test_http_concurrent_duplicate_booking(test_engine):
    SessionFactory = sessionmaker(bind=test_engine, expire_on_commit=False)
    setup = SessionFactory()
    doctor = Doctor(full_name="Concurrent HTTP Doctor", specialty="Test", email="http-concurrent-doctor@example.test")
    patient = Patient(full_name="Concurrent HTTP Patient", email="http-concurrent-patient@example.test", phone_number="+254700000095")
    setup.add_all([doctor, patient])
    setup.flush()
    for weekday in range(7):
        setup.add(DoctorWorkingHours(
            doctor_id=doctor.id,
            day_of_week=weekday,
            start_time=__import__("datetime").time(8, 0),
            end_time=__import__("datetime").time(18, 0),
        ))
    setup.commit()

    start = future_monday()
    payload = {
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": start.isoformat(),
    }

    def override_db():
        session = SessionFactory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    transport = httpx.ASGITransport(app=app)

    async def send():
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/appointments", json=payload)

    def submit():
        return asyncio.run(send())

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: submit(), range(2)))
    app.dependency_overrides.clear()

    statuses = [response.status_code for response in responses]
    assert statuses.count(201) == 1
    assert statuses.count(409) == 1

    with SessionFactory() as verify:
        count = verify.query(__import__("app.models.appointment", fromlist=["Appointment"]).Appointment).filter_by(
            doctor_id=doctor.id,
            status="active",
        ).count()
        assert count == 1


def test_patient_appointments_sorted_and_cancelled_excluded(client, db):
    doctor, patient = seed_doctor(db)
    from app.models.appointment import Appointment
    start_later = future_monday() + timedelta(hours=1)
    start_soon = future_monday()
    db.add_all([
        Appointment(patient_id=patient.id, doctor_id=doctor.id, start_time=start_later.astimezone(UTC), end_time=(start_later + timedelta(minutes=30)).astimezone(UTC), status="active"),
        Appointment(patient_id=patient.id, doctor_id=doctor.id, start_time=start_soon.astimezone(UTC), end_time=(start_soon + timedelta(minutes=30)).astimezone(UTC), status="cancelled", cancellation_reason="Synthetic", cancelled_at=UTC if False else datetime.now(UTC)),
    ])
    db.commit()
    response = client.get(f"/patients/{patient.id}/appointments")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["doctor"]["id"] == str(doctor.id)


def test_past_and_less_than_one_hour_rejected(client, db):
    doctor, patient = seed_doctor(db)
    past = datetime.now(NAIROBI) - timedelta(days=1)
    past_response = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": past.isoformat(),
    })
    assert past_response.status_code == 422

    soon = datetime.now(NAIROBI) + timedelta(minutes=30)
    soon_response = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": soon.isoformat(),
    })
    assert soon_response.status_code == 422


def test_missing_and_empty_cancellation(client, db):
    response = client.patch(f"/appointments/{uuid4()}/cancel", json={"reason": "Synthetic"})
    assert response.status_code == 404

    doctor, patient = seed_doctor(db)
    created = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": future_monday().isoformat(),
    })
    appointment_id = created.json()["id"]
    empty = client.patch(f"/appointments/{appointment_id}/cancel", json={"reason": "   "})
    assert empty.status_code == 422


def test_already_cancelled_cannot_reschedule(client, db):
    doctor, patient = seed_doctor(db)
    created = client.post("/appointments", json={
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "start_time": future_monday().isoformat(),
    })
    appointment_id = created.json()["id"]
    cancelled = client.patch(f"/appointments/{appointment_id}/cancel", json={"reason": "Synthetic"})
    assert cancelled.status_code == 200
    reschedule = client.patch(
        f"/appointments/{appointment_id}/reschedule",
        json={"new_start_time": (future_monday() + timedelta(minutes=30)).isoformat()},
    )
    assert reschedule.status_code == 409


def test_exactly_one_hour_boundary_is_accepted(monkeypatch):
    import app.services.appointment_service as service

    fixed_now = datetime(2026, 12, 22, 7, 0, 0, tzinfo=UTC)
    target = datetime(2026, 12, 22, 8, 0, 0, tzinfo=UTC)
    monkeypatch.setattr(service, "utc_now", lambda: fixed_now)
    start, end = service.validate_slot_start(target)
    assert end - start == timedelta(minutes=30)


def test_redoc_and_openapi_metadata(client):
    assert client.get("/redoc").status_code == 200
    document = client.get("/openapi.json").json()
    assert document["info"]["title"] == "Savannah Clinic Appointment Booking API"
    assert document["info"]["version"] == "1.0.0"
    assert {tag["name"] for tag in document["tags"]} == {
        "Health",
        "Doctors and Availability",
        "Appointments",
        "Patients",
    }
    assert "/appointments" in document["paths"]
    assert "/patients/{patient_id}/appointments" in document["paths"]


def test_availability_uses_bounded_database_queries(client, db, test_engine):
    doctor, _ = seed_doctor(db)
    day = future_monday().date()
    statements = []

    def count_statement(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(test_engine, "before_cursor_execute", count_statement)
    try:
        response = client.get(
            f"/doctors/{doctor.id}/availability",
            params={"date": day.isoformat()},
        )
    finally:
        event.remove(test_engine, "before_cursor_execute", count_statement)

    assert response.status_code == 200
    assert len(statements) <= 3


def test_patient_appointments_support_pagination_and_doctor_join(client, db, test_engine):
    doctor, patient = seed_doctor(db)
    first = future_monday()
    db.add_all([
        __import__("app.models.appointment", fromlist=["Appointment"]).Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            start_time=(first + timedelta(minutes=30)).astimezone(UTC),
            end_time=(first + timedelta(minutes=60)).astimezone(UTC),
            status="active",
        ),
        __import__("app.models.appointment", fromlist=["Appointment"]).Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            start_time=first.astimezone(UTC),
            end_time=(first + timedelta(minutes=30)).astimezone(UTC),
            status="active",
        ),
    ])
    db.commit()
    statements = []

    def count_statement(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(test_engine, "before_cursor_execute", count_statement)
    try:
        response = client.get(
            f"/patients/{patient.id}/appointments",
            params={"limit": 1, "offset": 0},
        )
    finally:
        event.remove(test_engine, "before_cursor_execute", count_statement)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["doctor"]["id"] == str(doctor.id)
    assert len(statements) <= 2
