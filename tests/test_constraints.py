from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from concurrent.futures import ThreadPoolExecutor

from app.core.timezone import UTC
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.patient import Patient


NAIROBI = ZoneInfo("Africa/Nairobi")


def test_exact_duration_constraint(db):
    doctor = Doctor(full_name="Doctor", specialty="Test", email="constraint-doctor@example.test")
    patient = Patient(full_name="Patient", email="constraint-patient@example.test", phone_number="+254700000099")
    db.add_all([doctor, patient])
    db.flush()
    start = datetime.now(UTC) + timedelta(days=10)
    appointment = Appointment(
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_time=start,
        end_time=start + timedelta(minutes=31),
        status="active",
    )
    db.add(appointment)
    try:
        db.flush()
        assert False, "Expected exact-duration constraint"
    except IntegrityError:
        db.rollback()


def _constraint_records(db):
    doctor = Doctor(full_name="Overlap Doctor", specialty="Test", email="overlap-doctor@example.test")
    patient = Patient(full_name="Overlap Patient", email="overlap-patient@example.test", phone_number="+254700000098")
    db.add_all([doctor, patient])
    db.flush()
    return doctor, patient


def test_overlapping_active_appointments_are_rejected(db):
    doctor, patient = _constraint_records(db)
    start = datetime.now(UTC) + timedelta(days=20)
    first = Appointment(doctor_id=doctor.id, patient_id=patient.id, start_time=start, end_time=start + timedelta(minutes=30), status="active")
    db.add(first)
    db.flush()

    overlapping = Appointment(
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_time=start + timedelta(minutes=15),
        end_time=start + timedelta(minutes=45),
        status="active",
    )
    db.add(overlapping)
    try:
        db.flush()
        assert False, "Expected exclusion constraint"
    except IntegrityError:
        db.rollback()


def test_adjacent_active_appointments_are_allowed(db):
    doctor, patient = _constraint_records(db)
    start = datetime.now(UTC) + timedelta(days=21)
    db.add_all([
        Appointment(doctor_id=doctor.id, patient_id=patient.id, start_time=start, end_time=start + timedelta(minutes=30), status="active"),
        Appointment(doctor_id=doctor.id, patient_id=patient.id, start_time=start + timedelta(minutes=30), end_time=start + timedelta(minutes=60), status="active"),
    ])
    db.flush()


def test_simultaneous_duplicate_inserts_have_one_winner(test_engine):
    SetupSession = sessionmaker(bind=test_engine, expire_on_commit=False)
    setup = SetupSession()
    doctor = Doctor(full_name="Concurrent Doctor", specialty="Test", email="concurrent-doctor@example.test")
    patient = Patient(full_name="Concurrent Patient", email="concurrent-patient@example.test", phone_number="+254700000096")
    setup.add_all([doctor, patient])
    setup.commit()

    start = datetime.now(UTC) + timedelta(days=30)

    def insert() -> str:
        session = SetupSession()
        try:
            session.add(Appointment(
                doctor_id=doctor.id,
                patient_id=patient.id,
                start_time=start,
                end_time=start + timedelta(minutes=30),
                status="active",
            ))
            session.commit()
            return "committed"
        except IntegrityError:
            session.rollback()
            return "conflict"
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: insert(), range(2)))
    assert results.count("committed") == 1
    assert results.count("conflict") == 1
