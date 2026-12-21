from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
)
from app.services.appointment_service import (
    cancel_appointment,
    create_appointment,
    reschedule_appointment,
)

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book_appointment(payload: AppointmentCreateRequest, db: Session = Depends(get_db)):
    return create_appointment(db, payload.patient_id, payload.doctor_id, payload.start_time)


@router.patch("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel(payload: AppointmentCancelRequest, appointment_id: UUID, db: Session = Depends(get_db)):
    return cancel_appointment(db, appointment_id, payload.reason)


@router.patch("/{appointment_id}/reschedule", response_model=AppointmentResponse)
def reschedule(payload: AppointmentRescheduleRequest, appointment_id: UUID, db: Session = Depends(get_db)):
    return reschedule_appointment(db, appointment_id, payload.new_start_time)
