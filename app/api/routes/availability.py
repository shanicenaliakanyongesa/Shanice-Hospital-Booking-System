from datetime import date as date_type
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.appointment import AvailabilityResponse, SlotResponse
from app.services.appointment_service import get_availability
from app.services.errors import ApiError

router = APIRouter(prefix="/doctors", tags=["Availability"])


@router.get("/{doctor_id}/availability", response_model=AvailabilityResponse)
def availability(
    doctor_id: UUID,
    date: str = Query(..., description="Calendar date in YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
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
