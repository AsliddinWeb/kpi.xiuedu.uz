"""Rol HEMIS lavozimidan avtomatik: qo'lda belgilangan rollar qulflanadi

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: Union[str, None] = "0026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("role_locked", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Shu paytgacha berilgan barcha rollarni administrator qo'lda qo'ygan.
    op.execute("UPDATE users SET role_locked = true WHERE role <> 'employee'")
    op.add_column("category_responsibles", sa.Column("from_hemis", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("category_responsibles", "from_hemis")
    op.drop_column("users", "role_locked")
