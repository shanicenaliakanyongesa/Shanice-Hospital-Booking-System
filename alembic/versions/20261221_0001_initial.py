"""Create clinic appointment foundation.

Revision ID: 20261221_0001
Revises:
Create Date: 2026-12-21
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261221_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "doctors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("specialty", sa.String(200), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("email", name="uq_doctors_email"),
    )

    op.create_table(
        "patients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("phone_number", sa.String(40), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("email", name="uq_patients_email"),
    )

    op.create_table(
        "doctor_working_hours",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(timezone=False), nullable=False),
        sa.Column("end_time", sa.Time(timezone=False), nullable=False),
        sa.CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="ck_working_hours_valid_weekday"),
        sa.CheckConstraint("end_time > start_time", name="ck_working_hours_valid_period"),
        sa.CheckConstraint(
            "EXTRACT(MINUTE FROM start_time) IN (0,30) AND EXTRACT(SECOND FROM start_time)=0 "
            "AND EXTRACT(MINUTE FROM end_time) IN (0,30) AND EXTRACT(SECOND FROM end_time)=0",
            name="ck_working_hours_slot_grid",
        ),
    )
    op.create_index("ix_doctor_working_hours_doctor_id", "doctor_working_hours", ["doctor_id"])

    op.create_table(
        "appointments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("start_time", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("end_time", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("cancellation_reason", sa.String(500), nullable=True),
        sa.Column("cancelled_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("end_time > start_time", name="ck_appointment_end_after_start"),
        sa.CheckConstraint("end_time = start_time + interval '30 minutes'", name="ck_appointment_exact_duration"),
        sa.CheckConstraint("status IN ('active','cancelled')", name="ck_appointment_valid_status"),
        sa.CheckConstraint(
            "(status='cancelled' AND cancellation_reason IS NOT NULL AND btrim(cancellation_reason)<>'' AND cancelled_at IS NOT NULL)"
            " OR (status='active' AND cancellation_reason IS NULL AND cancelled_at IS NULL)",
            name="ck_appointment_cancellation_details",
        ),
    )
    op.create_index("ix_appointments_doctor_start", "appointments", ["doctor_id", "start_time"])
    op.create_index("ix_appointments_patient_start", "appointments", ["patient_id", "start_time"])
    op.create_index("ix_appointments_status_start", "appointments", ["status", "start_time"])
    op.execute(
        "CREATE UNIQUE INDEX uq_active_appointment_doctor_start "
        "ON appointments (doctor_id, start_time) WHERE status = 'active'"
    )
    op.execute(
        "ALTER TABLE appointments ADD CONSTRAINT uq_active_appointment_no_overlap "
        "EXCLUDE USING gist (doctor_id WITH =, "
        "tstzrange(start_time, end_time, '[)') WITH &&) "
        "WHERE (status = 'active')"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE appointments DROP CONSTRAINT IF EXISTS uq_active_appointment_no_overlap")
    op.execute("DROP INDEX IF EXISTS uq_active_appointment_doctor_start")
    op.drop_index("ix_appointments_status_start", table_name="appointments")
    op.drop_index("ix_appointments_patient_start", table_name="appointments")
    op.drop_index("ix_appointments_doctor_start", table_name="appointments")
    op.drop_table("appointments")
    op.drop_index("ix_doctor_working_hours_doctor_id", table_name="doctor_working_hours")
    op.drop_table("doctor_working_hours")
    op.drop_table("patients")
    op.drop_table("doctors")
