from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.appointment import DoctorSummaryResponse, PatientAppointmentResponse
from app.services.appointment_service import get_patient_appointments

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get("/{patient_id}/appointments", response_model=list[PatientAppointmentResponse])
def patient_appointments(patient_id: UUID, db: Session = Depends(get_db)):
    appointments = get_patient_appointments(db, patient_id)
    return [
        PatientAppointmentResponse(
            id=appointment.id,
            doctor=DoctorSummaryResponse(
                id=appointment.doctor.id,
                full_name=appointment.doctor.full_name,
                specialty=appointment.doctor.specialty,
            ),
            start_time=appointment.start_time,
            end_time=appointment.end_time,
            status=appointment.status,
        )
        for appointment in appointments
    ]
