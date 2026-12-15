"""Shaxsiy ish reja qaytadan: bo'limlar, soatlar, kelishish va tasdiq bosqichlari, tarix

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-15

Eski rejalar (faqat "band + soni") yo'qolmaydi: qatorlari bo'limlarga ko'chadi, faol reja qoralama bo'lib qoladi.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: Union[str, None] = "0025"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.alter_column("work_plans", "status", server_default=None)
    op.execute("ALTER TABLE work_plans ALTER COLUMN status TYPE varchar(20) USING status::text")
    op.execute("UPDATE work_plans SET status = 'draft' WHERE status = 'active'")
    op.execute("DROP TYPE work_plan_status")
    op.add_column("work_plans", sa.Column("hemis_hours", sa.JSON(), nullable=True))
    op.add_column("work_plans", sa.Column("hemis_hours_at", TZ, nullable=True))

    for column in (
        sa.Column("section", sa.String(20), nullable=True),
        sa.Column("work_type", sa.String(20), nullable=False, server_default="custom"),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("semester", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quantity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("kpi_key", sa.String(60), nullable=True),
        sa.Column("state", sa.String(20), nullable=False, server_default="active"),
        sa.Column("added_later", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("done_quantity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("done_note", sa.Text(), nullable=True),
    ):
        op.add_column("work_plan_items", column)
    op.execute(
        """
        UPDATE work_plan_items w SET
          section = CASE c.code WHEN 'science' THEN 'research' WHEN 'social' THEN 'mentoring'
                                WHEN 'international' THEN 'development' ELSE 'methodical' END,
          title = i.name || COALESCE(' (' || NULLIF(w.notes, '') || ')', ''),
          quantity = w.planned_count,
          kpi_key = CASE WHEN EXISTS (SELECT 1 FROM kpi_indicator_sub_items s WHERE s.kpi_indicator_id = i.id)
                         THEN NULL ELSE i.key END
        FROM kpi_indicators i JOIN kpi_categories c ON c.id = i.kpi_category_id
        WHERE i.id = w.kpi_indicator_id
        """
    )
    op.alter_column("work_plan_items", "section", nullable=False)
    op.alter_column("work_plan_items", "title", nullable=False)
    for name in ("kpi_indicator_id", "planned_count", "notes"):
        op.drop_column("work_plan_items", name)
    op.create_index("ix_work_plan_items_work_plan_id", "work_plan_items", ["work_plan_id"])

    op.create_table(
        "work_plan_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_plan_id", sa.Integer(), sa.ForeignKey("work_plans.id"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("semester", sa.Integer(), nullable=True),
        sa.Column("verdict", sa.String(20), nullable=True),
        sa.Column("created_at", TZ, server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_work_plan_events_work_plan_id", "work_plan_events", ["work_plan_id"])
    op.execute(
        "CREATE TRIGGER work_plan_events_immutable BEFORE UPDATE OR DELETE ON work_plan_events "
        "FOR EACH ROW EXECUTE FUNCTION forbid_log_change()"
    )


def downgrade() -> None:
    raise NotImplementedError("0026 orqaga qaytarilmaydi - zaxira nusxadan tiklang (ops/restore.sh)")
