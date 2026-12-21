import uuid
from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Time
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DoctorWorkingHours(Base):
    __tablename__ = "doctor_working_hours"
    __table_args__ = (
        CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="ck_working_hours_valid_weekday"),
        CheckConstraint("end_time > start_time", name="ck_working_hours_valid_period"),
        CheckConstraint(
            "EXTRACT(MINUTE FROM start_time) IN (0, 30)"
            " AND EXTRACT(SECOND FROM start_time) = 0"
            " AND EXTRACT(MINUTE FROM end_time) IN (0, 30)"
            " AND EXTRACT(SECOND FROM end_time) = 0",
            name="ck_working_hours_slot_grid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    end_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)

    doctor: Mapped["Doctor"] = relationship(back_populates="working_hours")
