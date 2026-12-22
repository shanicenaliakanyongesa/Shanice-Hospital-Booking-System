from datetime import date as date_type
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.appointment import AvailabilityResponse, SlotResponse, ErrorResponse
from app.services.appointment_service import get_availability
from app.services.errors import ApiError

router = APIRouter(prefix="/doctors", tags=["Doctors and Availability"])


@router.get(
    "/{doctor_id}/availability",
    response_model=AvailabilityResponse,
    summary="Get available appointment slots",
    description=(
        "Calculate 30-minute available slots for an active doctor on an Africa/Nairobi "
        "calendar date. Slots outside working periods, inside breaks, in the past, less "
        "than one hour ahead, or overlapping active appointments are excluded."
    ),
    responses={
        404: {"description": "Doctor was not found.", "model": ErrorResponse},
        409: {"description": "Doctor is inactive.", "model": ErrorResponse},
        422: {"description": "Date is invalid or does not use YYYY-MM-DD.", "model": ErrorResponse},
    },
)
def availability(
    doctor_id: UUID,
    date: str = Query(
        ...,
        description="Nairobi clinic calendar date in YYYY-MM-DD format.",
        examples=["2026-12-23"],
    ),
    db: Session = Depends(get_db),
) -> AvailabilityResponse:
    """Resolve a Nairobi date and return UTC slot boundaries."""
    try:
        day = date_type.fromisoformat(date)
    except ValueError as exc:
        raise ApiError(422, "invalid_date", "Date must use YYYY-MM-DD format") from exc

    slots = get_availability(db, doctor_id, day)
    return AvailabilityResponse(
        doctor_id=doctor_id,
        date=day.isoformat(),
        timezone="Africa/Nairobi",
        available_slots=[SlotResponse(start_time=start, end_time=end) for start, end in slots],
    )
