from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def validate_timezone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include timezone information")
    return value


class AppointmentCreateRequest(BaseModel):
    patient_id: UUID
    doctor_id: UUID
    start_time: datetime

    _timezone = field_validator("start_time")(validate_timezone)


class AppointmentCancelRequest(BaseModel):
    reason: str = Field(min_length=1)

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Cancellation reason is required")
        return value.strip()


class AppointmentRescheduleRequest(BaseModel):
    new_start_time: datetime

    _timezone = field_validator("new_start_time")(validate_timezone)


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    doctor_id: UUID
    start_time: datetime
    end_time: datetime
    status: str
    cancellation_reason: str | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class SlotResponse(BaseModel):
    start_time: datetime
    end_time: datetime


class AvailabilityResponse(BaseModel):
    doctor_id: UUID
    date: str
    timezone: str
    available_slots: list[SlotResponse]


class DoctorSummaryResponse(BaseModel):
    id: UUID
    full_name: str
    specialty: str


class PatientAppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doctor: DoctorSummaryResponse
    start_time: datetime
    end_time: datetime
    status: str
