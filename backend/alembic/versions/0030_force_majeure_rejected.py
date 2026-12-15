"""force_majeure_status: rad etilgan xabar "yakunlangan"dan farqlanadi

Revision ID: 0030
Revises: 0029
"""

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE force_majeure_status ADD VALUE IF NOT EXISTS 'rejected'")


def downgrade() -> None:
    # PostgreSQL enum qiymatini o'chira olmaydi; qatorlar avvalgi ma'nosiga qaytariladi.
    op.execute("UPDATE force_majeure_declarations SET status = 'resolved' WHERE status::text = 'rejected'")
