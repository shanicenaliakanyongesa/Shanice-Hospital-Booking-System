from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.appointment import DoctorSummaryResponse, PatientAppointmentResponse, ErrorResponse
from app.services.appointment_service import get_patient_appointments

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get(
    "/{patient_id}/appointments",
    response_model=list[PatientAppointmentResponse],
    summary="List upcoming patient appointments",
    description=(
        "Return the patient's upcoming active appointments sorted by start time ascending. "
        "Cancelled and past appointments are excluded. Optional limit and offset parameters "
        "provide pagination; omitted parameters preserve the unpaginated ascending list behaviour "
        "with a default limit of 100."
    ),
    responses={
        404: {"description": "Patient was not found.", "model": ErrorResponse},
        422: {"description": "Pagination parameters are invalid.", "model": ErrorResponse},
    },
)
def patient_appointments(
    patient_id: UUID,
    limit: int = Query(100, ge=1, le=500, description="Maximum appointments to return."),
    offset: int = Query(0, ge=0, description="Number of matching appointments to skip."),
    db: Session = Depends(get_db),
) -> list[PatientAppointmentResponse]:
    """Return only upcoming active appointment fields and doctor summaries."""
    appointments = get_patient_appointments(db, patient_id, limit=limit, offset=offset)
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
