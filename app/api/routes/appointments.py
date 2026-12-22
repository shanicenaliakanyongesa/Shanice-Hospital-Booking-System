from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
    ErrorResponse,
)
from app.services.appointment_service import (
    cancel_appointment,
    create_appointment,
    reschedule_appointment,
)

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post(
    "",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Book an appointment",
    description=(
        "Create a 30-minute active appointment for a patient and doctor. "
        "The start must include timezone information, align to :00 or :30, fit one "
        "Africa/Nairobi working period, be at least one hour ahead, and have no conflict."
    ),
    responses={
        404: {"description": "Patient or doctor was not found.", "model": ErrorResponse},
        409: {"description": "The slot conflicts or the doctor is inactive.", "model": ErrorResponse},
        422: {"description": "The timestamp or booking slot violates business rules.", "model": ErrorResponse},
    },
)
def book_appointment(payload: AppointmentCreateRequest, db: Session = Depends(get_db)) -> AppointmentResponse:
    """Validate and persist a clinic appointment."""
    return create_appointment(db, payload.patient_id, payload.doctor_id, payload.start_time)


@router.patch(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    summary="Cancel an appointment",
    description=(
        "Cancel an active appointment and release its slot. A non-empty cancellation "
        "reason is required. A cancelled appointment cannot be cancelled again."
    ),
    responses={
        404: {"description": "Appointment was not found.", "model": ErrorResponse},
        409: {"description": "Appointment is already cancelled.", "model": ErrorResponse},
        422: {"description": "Cancellation reason is missing or invalid.", "model": ErrorResponse},
    },
)
def cancel(payload: AppointmentCancelRequest, appointment_id: UUID, db: Session = Depends(get_db)) -> AppointmentResponse:
    """Cancel an appointment while preserving its history."""
    return cancel_appointment(db, appointment_id, payload.reason)


@router.patch(
    "/{appointment_id}/reschedule",
    response_model=AppointmentResponse,
    summary="Reschedule an appointment",
    description=(
        "Move an active appointment to a replacement 30-minute start time. "
        "The original patient and doctor are retained. Cancelled appointments cannot "
        "be rescheduled, and a failed reschedule preserves the original appointment."
    ),
    responses={
        404: {"description": "Appointment was not found.", "model": ErrorResponse},
        409: {"description": "Replacement conflicts or the appointment is cancelled.", "model": ErrorResponse},
        422: {"description": "Replacement timestamp or slot violates business rules.", "model": ErrorResponse},
    },
)
def reschedule(payload: AppointmentRescheduleRequest, appointment_id: UUID, db: Session = Depends(get_db)) -> AppointmentResponse:
    """Replace only the appointment's start and end times."""
    return reschedule_appointment(db, appointment_id, payload.new_start_time)
