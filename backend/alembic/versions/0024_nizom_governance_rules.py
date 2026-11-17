"""Correction-plan ladder fields, force-majeure notice tracking, period deadlines

Revision ID: 0024
Revises: 0023
Create Date: 2026-11-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: Union[str, None] = "0023"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("correction_plans", sa.Column("target_months", sa.Integer(), nullable=False, server_default="3"))
    op.add_column("correction_plans", sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("correction_plans", sa.Column("min_score_met", sa.Boolean(), nullable=True))
    op.add_column("correction_plans", sa.Column("load_restored", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column(
        "correction_plans", sa.Column("positive_dynamics", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column("force_majeure_declarations", sa.Column("event_date", sa.Date(), nullable=True))
    op.add_column(
        "force_majeure_declarations", sa.Column("late_notice", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.create_table(
        "period_deadlines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("period", sa.String(length=9), nullable=False, unique=True),
        sa.Column("ariza_deadline", sa.Date(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("period_deadlines")
    op.drop_column("force_majeure_declarations", "late_notice")
    op.drop_column("force_majeure_declarations", "event_date")
    op.drop_column("correction_plans", "positive_dynamics")
    op.drop_column("correction_plans", "load_restored")
    op.drop_column("correction_plans", "min_score_met")
    op.drop_column("correction_plans", "deadline_at")
    op.drop_column("correction_plans", "target_months")
