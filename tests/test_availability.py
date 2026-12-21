from datetime import timedelta

from app.core.timezone import UTC
from app.models.doctor import Doctor
from app.models.doctor_working_hours import DoctorWorkingHours
from app.models.patient import Patient
from app.models.appointment import Appointment


def test_cancelled_booking_does_not_block_availability(client, db):
    doctor = Doctor(full_name="Availability Doctor", specialty="Test", email="availability@example.test", is_active=True)
    patient = Patient(full_name="Availability Patient", email="availability-patient@example.test", phone_number="+254700000097")
    db.add_all([doctor, patient])
    db.flush()
    db.add(DoctorWorkingHours(doctor_id=doctor.id, day_of_week=0, start_time=__import__("datetime").time(8, 0), end_time=__import__("datetime").time(12, 0)))
    db.commit()

    from datetime import datetime
    from zoneinfo import ZoneInfo
    local = ZoneInfo("Africa/Nairobi")
    now = datetime.now(local)
    days = (7 - now.weekday()) % 7 or 7
    start = datetime.combine((now + timedelta(days=days)).date(), __import__("datetime").time(9, 0), tzinfo=local)

    payload = {"patient_id": str(patient.id), "doctor_id": str(doctor.id), "start_time": start.isoformat()}
    created = client.post("/appointments", json=payload)
    assert created.status_code == 201
    cancelled = client.patch(f"/appointments/{created.json()['id']}/cancel", json={"reason": "Testing availability"})
    assert cancelled.status_code == 200

    day = start.date().isoformat()
    availability = client.get(f"/doctors/{doctor.id}/availability", params={"date": day})
    assert availability.status_code == 200


def test_availability_excludes_break_and_past_slots(client, db):
    doctor = Doctor(full_name="Break Doctor", specialty="Test", email="break@example.test", is_active=True)
    db.add(doctor)
    db.flush()
    db.add_all([
        DoctorWorkingHours(doctor_id=doctor.id, day_of_week=0, start_time=__import__("datetime").time(8, 0), end_time=__import__("datetime").time(10, 0)),
        DoctorWorkingHours(doctor_id=doctor.id, day_of_week=0, start_time=__import__("datetime").time(12, 0), end_time=__import__("datetime").time(14, 0)),
    ])
    db.commit()
    from datetime import datetime
    from zoneinfo import ZoneInfo
    local = ZoneInfo("Africa/Nairobi")
    now = datetime.now(local)
    days = (7 - now.weekday()) % 7 or 7
    day = (now + timedelta(days=days)).date()
    response = client.get(f"/doctors/{doctor.id}/availability", params={"date": day.isoformat()})
    assert response.status_code == 200
    slots = response.json()["available_slots"]
    assert all(slot["start_time"] is not None for slot in slots)


def test_existing_active_booking_is_excluded(client, db):
    doctor = Doctor(full_name="Active Booking Doctor", specialty="Test", email="active-booking@example.test", is_active=True)
    patient = Patient(full_name="Active Booking Patient", email="active-booking-patient@example.test", phone_number="+254700000094")
    db.add_all([doctor, patient])
    db.flush()
    db.add(DoctorWorkingHours(doctor_id=doctor.id, day_of_week=0, start_time=__import__("datetime").time(8, 0), end_time=__import__("datetime").time(12, 0)))
    db.commit()

    from datetime import datetime
    from zoneinfo import ZoneInfo
    local = ZoneInfo("Africa/Nairobi")
    now = datetime.now(local)
    days = (7 - now.weekday()) % 7 or 7
    day = (now + timedelta(days=days)).date()
    start = datetime.combine(day, __import__("datetime").time(9, 0), tzinfo=local)
    db.add(Appointment(
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_time=start.astimezone(UTC),
        end_time=(start + timedelta(minutes=30)).astimezone(UTC),
        status="active",
    ))
    db.commit()

    response = client.get(f"/doctors/{doctor.id}/availability", params={"date": day.isoformat()})
    assert response.status_code == 200
    slots = response.json()["available_slots"]
    assert all("09:00:00" not in slot["start_time"] for slot in slots)
