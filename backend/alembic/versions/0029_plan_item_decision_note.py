"""work_plan_items.decision_note: qo'shimcha ish nega rad etilgani qatorning o'zida ko'rinadi

Revision ID: 0029
Revises: 0028
"""

import sqlalchemy as sa

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("work_plan_items", sa.Column("decision_note", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("work_plan_items", "decision_note")
