from datetime import date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.timezone import CLINIC_TIMEZONE, UTC, APPOINTMENT_DURATION, utc_now
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.doctor_working_hours import DoctorWorkingHours
from app.models.patient import Patient
from app.services.errors import ApiError


def validate_slot_start(value: datetime) -> tuple[datetime, datetime]:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ApiError(422, "naive_timestamp", "Timestamp must include timezone information")
    utc_value = value.astimezone(UTC)
    local_value = utc_value.astimezone(CLINIC_TIMEZONE)
    if local_value.minute not in (0, 30) or local_value.second or local_value.microsecond:
        raise ApiError(422, "invalid_slot_alignment", "Appointment start must align to :00 or :30")
    now = utc_now()
    if utc_value < now:
        raise ApiError(422, "past_appointment", "Appointment cannot be in the past")
    if utc_value < now + timedelta(hours=1):
        raise ApiError(422, "too_soon", "Appointment must be at least one hour ahead")
    return utc_value, utc_value + APPOINTMENT_DURATION


def validate_working_hours(db: Session, doctor_id: UUID, start_utc: datetime, end_utc: datetime) -> None:
    local_start = start_utc.astimezone(CLINIC_TIMEZONE)
    local_end = end_utc.astimezone(CLINIC_TIMEZONE)
    if local_end.astimezone(CLINIC_TIMEZONE).date() != local_start.date():
        raise ApiError(422, "outside_working_hours", "Appointment must fit within one working period")

    periods = db.scalars(
        select(DoctorWorkingHours).where(
            DoctorWorkingHours.doctor_id == doctor_id,
            DoctorWorkingHours.day_of_week == local_start.weekday(),
        )
    ).all()
    local_time = local_start.time().replace(tzinfo=None)
    local_end_time = local_end.time().replace(tzinfo=None)
    if not any(p.start_time <= local_time and local_end_time <= p.end_time for p in periods):
        raise ApiError(422, "outside_working_hours", "Appointment is outside working hours")


def find_active_conflict(db: Session, doctor_id: UUID, start_utc: datetime, end_utc: datetime, exclude_id: UUID | None = None) -> bool:
    statement = select(Appointment.id).where(
        Appointment.doctor_id == doctor_id,
        Appointment.status == "active",
        Appointment.start_time < end_utc,
        Appointment.end_time > start_utc,
    )
    if exclude_id is not None:
        statement = statement.where(Appointment.id != exclude_id)
    return db.scalar(statement) is not None


def create_appointment(db: Session, patient_id: UUID, doctor_id: UUID, start_time: datetime) -> Appointment:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise ApiError(404, "patient_not_found", "Patient not found")
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise ApiError(404, "doctor_not_found", "Doctor not found")
    if not doctor.is_active:
        raise ApiError(409, "inactive_doctor", "Doctor is not active")

    start_utc, end_utc = validate_slot_start(start_time)
    validate_working_hours(db, doctor_id, start_utc, end_utc)
    if find_active_conflict(db, doctor_id, start_utc, end_utc):
        raise ApiError(409, "appointment_conflict", "The appointment slot conflicts with an existing booking")

    appointment = Appointment(
        patient_id=patient_id,
        doctor_id=doctor_id,
        start_time=start_utc,
        end_time=end_utc,
        status="active",
    )
    db.add(appointment)
    try:
        db.flush()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "appointment_conflict", "The appointment slot conflicts with an existing booking") from exc
    db.refresh(appointment)
    return appointment


def get_availability(db: Session, doctor_id: UUID, day: date) -> list[tuple[datetime, datetime]]:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise ApiError(404, "doctor_not_found", "Doctor not found")
    if not doctor.is_active:
        raise ApiError(409, "inactive_doctor", "Doctor is not active")

    periods = db.scalars(
        select(DoctorWorkingHours).where(
            DoctorWorkingHours.doctor_id == doctor_id,
            DoctorWorkingHours.day_of_week == day.weekday(),
        )
    ).all()

    day_start = datetime.combine(day, time.min, tzinfo=CLINIC_TIMEZONE).astimezone(UTC)
    day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=CLINIC_TIMEZONE).astimezone(UTC)
    active_appointments = db.scalars(
        select(Appointment).where(
            Appointment.doctor_id == doctor_id,
            Appointment.status == "active",
            Appointment.start_time < day_end,
            Appointment.end_time > day_start,
        )
    ).all()

    slots: list[tuple[datetime, datetime]] = []
    now = utc_now()
    cutoff = now + timedelta(hours=1)
    for period in periods:
        local_start = datetime.combine(day, period.start_time, tzinfo=CLINIC_TIMEZONE)
        period_end = datetime.combine(day, period.end_time, tzinfo=CLINIC_TIMEZONE)
        cursor = local_start.astimezone(UTC)
        utc_period_end = period_end.astimezone(UTC)
        while cursor + APPOINTMENT_DURATION <= utc_period_end:
            end = cursor + APPOINTMENT_DURATION
            if cursor >= now and cursor >= cutoff:
                if not any(
                    appointment.start_time < end and appointment.end_time > cursor
                    for appointment in active_appointments
                ):
                    slots.append((cursor, end))
            cursor = end
    return sorted(slots, key=lambda slot: slot[0])


def cancel_appointment(db: Session, appointment_id: UUID, reason: str) -> Appointment:
    appointment = db.execute(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update()
    ).scalar_one_or_none()
    if appointment is None:
        raise ApiError(404, "appointment_not_found", "Appointment not found")
    if appointment.status == "cancelled":
        raise ApiError(409, "appointment_already_cancelled", "Appointment is already cancelled")

    appointment.status = "cancelled"
    appointment.cancellation_reason = reason.strip()
    appointment.cancelled_at = utc_now()
    try:
        db.commit()
        db.refresh(appointment)
        return appointment
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(422, "invalid_cancellation", "Cancellation request is invalid") from exc


def reschedule_appointment(db: Session, appointment_id: UUID, new_start_time: datetime) -> Appointment:
    appointment = db.execute(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update()
    ).scalar_one_or_none()
    if appointment is None:
        raise ApiError(404, "appointment_not_found", "Appointment not found")
    if appointment.status == "cancelled":
        raise ApiError(409, "appointment_cancelled", "Cancelled appointments cannot be rescheduled")

    start_utc, end_utc = validate_slot_start(new_start_time)
    validate_working_hours(db, appointment.doctor_id, start_utc, end_utc)
    if find_active_conflict(db, appointment.doctor_id, start_utc, end_utc, exclude_id=appointment.id):
        raise ApiError(409, "appointment_conflict", "The replacement slot conflicts with an existing booking")

    appointment.start_time = start_utc
    appointment.end_time = end_utc
    try:
        db.commit()
        db.refresh(appointment)
        return appointment
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "appointment_conflict", "The replacement slot conflicts with an existing booking") from exc


def get_patient_appointments(
    db: Session,
    patient_id: UUID,
    limit: int = 100,
    offset: int = 0,
) -> list[Appointment]:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise ApiError(404, "patient_not_found", "Patient not found")
    return list(db.scalars(
        select(Appointment)
        .options(joinedload(Appointment.doctor))
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status == "active",
            Appointment.start_time >= utc_now(),
        )
        .order_by(Appointment.start_time.asc())
        .limit(limit)
        .offset(offset)
    ).all())
