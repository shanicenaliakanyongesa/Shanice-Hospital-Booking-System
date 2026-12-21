from datetime import time
from uuid import UUID, uuid5, NAMESPACE_DNS

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.doctor_working_hours import DoctorWorkingHours
from app.models.patient import Patient


DOCTORS = [
    ("Dr. Amina Njoroge", "General Practice", "amina.njoroge@example.test"),
    ("Dr. Brian Otieno", "Pediatrics", "brian.otieno@example.test"),
    ("Dr. Carol Wanjiku", "Dermatology", "carol.wanjiku@example.test"),
    ("Dr. Daniel Mwangi", "Orthopedics", "daniel.mwangi@example.test"),
    ("Dr. Esther Kamau", "Cardiology", "esther.kamau@example.test"),
]

PATIENTS = [
    ("Synthetic Patient 01", "patient01@example.test", "+254700000001"),
    ("Synthetic Patient 02", "patient02@example.test", "+254700000002"),
    ("Synthetic Patient 03", "patient03@example.test", "+254700000003"),
    ("Synthetic Patient 04", "patient04@example.test", "+254700000004"),
    ("Synthetic Patient 05", "patient05@example.test", "+254700000005"),
]


def stable_uuid(value: str) -> UUID:
    return uuid5(NAMESPACE_DNS, value)


def seed(db: Session) -> dict[str, int]:
    if get_settings().app_env == "production":
        raise RuntimeError("Seed data is not allowed in production")

    doctor_count = 0
    period_count = 0
    patient_count = 0

    for index, (name, specialty, email) in enumerate(DOCTORS, start=1):
        doctor_id = stable_uuid(f"clinic-demo-doctor-{index}")
        doctor = db.get(Doctor, doctor_id)
        if doctor is None:
            doctor = Doctor(id=doctor_id, full_name=name, specialty=specialty, email=email, is_active=True)
            db.add(doctor)
            doctor_count += 1

        schedule = [
            (0, time(8, 0), time(12, 0)),
            (0, time(13, 0), time(17, 0)),
            (1, time(8, 30), time(12, 30)),
            (1, time(14, 0), time(17, 30)),
            (2, time(9, 0), time(13, 0)),
            (3, time(8, 0), time(12, 0)),
            (3, time(13, 30), time(16, 30)),
            (4, time(9, 30), time(15, 30)),
        ]
        for offset, start, end in schedule:
            period_id = stable_uuid(f"period-{doctor_id}-{offset}-{start.isoformat()}-{end.isoformat()}")
            if db.get(DoctorWorkingHours, period_id) is None:
                db.add(DoctorWorkingHours(
                    id=period_id,
                    doctor_id=doctor_id,
                    day_of_week=(offset + index - 1) % 7,
                    start_time=start,
                    end_time=end,
                ))
                period_count += 1

    for index, (name, email, phone) in enumerate(PATIENTS, start=1):
        patient_id = stable_uuid(f"clinic-demo-patient-{index}")
        if db.get(Patient, patient_id) is None:
            db.add(Patient(id=patient_id, full_name=name, email=email, phone_number=phone))
            patient_count += 1

    db.commit()
    return {"doctors": doctor_count, "working_hours": period_count, "patients": patient_count}


if __name__ == "__main__":
    with SessionLocal() as db:
        result = seed(db)
        print(result)
