from datetime import date, datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


def validate_timezone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include timezone information")
    return value


class AppointmentCreateRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{
                "patient_id": "2a1fc60b-3f8f-4f36-a7c9-f4e8e4f12a11",
                "doctor_id": "bb0f7e58-dcde-4be1-a6e5-51b8c8b28b31",
                "start_time": "2026-12-23T09:00:00+03:00",
            }]
        }
    )
    patient_id: UUID = Field(description="UUID of the synthetic patient making the appointment.")
    doctor_id: UUID = Field(description="UUID of the active clinic doctor.")
    start_time: datetime = Field(description="Timezone-aware ISO 8601 appointment start in Africa/Nairobi or another explicit offset.")

    _timezone = field_validator("start_time")(validate_timezone)


class AppointmentCancelRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"reason": "Patient is unable to attend"}]}
    )
    reason: str = Field(min_length=1, max_length=500, description="Reason for cancelling the active appointment.")

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Cancellation reason is required")
        return value.strip()


class AppointmentRescheduleRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{
                "new_start_time": "2026-12-23T10:00:00+03:00",
            }]
        }
    )
    new_start_time: datetime = Field(
        description="Timezone-aware ISO 8601 replacement start; the doctor and patient remain unchanged."
    )

    _timezone = field_validator("new_start_time")(validate_timezone)


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": {
            "id": "d2e64fa2-6fb0-42ef-b432-d96c5a0ec111",
            "patient_id": "2a1fc60b-3f8f-4f36-a7c9-f4e8e4f12a11",
            "doctor_id": "bb0f7e58-dcde-4be1-a6e5-51b8c8b28b31",
            "start_time": "2026-12-23T06:00:00Z",
            "end_time": "2026-12-23T06:30:00Z",
            "status": "active",
            "cancellation_reason": None,
            "cancelled_at": None,
            "created_at": "2026-12-22T08:15:00Z",
            "updated_at": "2026-12-22T08:15:00Z",
        }},
    )

    id: UUID = Field(description="Appointment identifier.")
    patient_id: UUID = Field(description="Patient identifier.")
    doctor_id: UUID = Field(description="Doctor identifier.")
    start_time: datetime = Field(description="Timezone-aware UTC appointment start.")
    end_time: datetime = Field(description="Timezone-aware UTC appointment end, exactly 30 minutes after start.")
    status: Literal["active", "cancelled"] = Field(description="Current enumerated appointment status.")
    cancellation_reason: str | None = Field(default=None, max_length=500, description="Reason when the appointment is cancelled.")
    cancelled_at: datetime | None = Field(default=None, description="Timezone-aware UTC cancellation time.")
    created_at: datetime = Field(description="Timezone-aware UTC creation time.")
    updated_at: datetime = Field(description="Timezone-aware UTC last-update time.")


class SlotResponse(BaseModel):
    start_time: datetime = Field(description="Timezone-aware UTC slot start.")
    end_time: datetime = Field(description="Timezone-aware UTC slot end.")


class AvailabilityResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "doctor_id": "bb0f7e58-dcde-4be1-a6e5-51b8c8b28b31",
        "date": "2026-12-23",
        "timezone": "Africa/Nairobi",
        "available_slots": [{
            "start_time": "2026-12-23T06:00:00Z",
            "end_time": "2026-12-23T06:30:00Z",
        }],
    }})
    doctor_id: UUID
    date: date
    timezone: Literal["Africa/Nairobi"]
    available_slots: list[SlotResponse]


class DoctorSummaryResponse(BaseModel):
    id: UUID = Field(description="Doctor identifier.")
    full_name: str = Field(description="Doctor display name.")
    specialty: str = Field(description="Doctor specialty.")


class PatientAppointmentResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": {
            "id": "d2e64fa2-6fb0-42ef-b432-d96c5a0ec111",
            "doctor": {
                "id": "bb0f7e58-dcde-4be1-a6e5-51b8c8b28b31",
                "full_name": "Dr. Synthetic Wanjiku",
                "specialty": "General Practice",
            },
            "start_time": "2026-12-23T06:00:00Z",
            "end_time": "2026-12-23T06:30:00Z",
            "status": "active",
        }},
    )

    id: UUID
    doctor: DoctorSummaryResponse
    start_time: datetime
    end_time: datetime
    status: Literal["active", "cancelled"]


class ErrorResponse(BaseModel):
    detail: str = Field(description="Human-readable application error detail.")
    code: str = Field(description="Stable machine-readable error code.")
