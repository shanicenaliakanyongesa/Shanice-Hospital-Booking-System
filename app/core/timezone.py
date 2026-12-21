from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

CLINIC_TIMEZONE = ZoneInfo("Africa/Nairobi")
UTC = timezone.utc
APPOINTMENT_DURATION = timedelta(minutes=30)


def utc_now() -> datetime:
    return datetime.now(UTC)


def clinic_midnight_utc(day: date) -> datetime:
    local_midnight = datetime.combine(day, time.min, tzinfo=CLINIC_TIMEZONE)
    return local_midnight.astimezone(UTC)


def next_clinic_midnight_utc(day: date) -> datetime:
    return clinic_midnight_utc(day + timedelta(days=1))


def is_timezone_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None
