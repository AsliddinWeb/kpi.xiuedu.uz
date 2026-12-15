"""notifications.needs_action: xabar odamdan ish kutyaptimi (ish bajarilgach o'chadi)

Revision ID: 0028
Revises: 0027
"""

import sqlalchemy as sa

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("notifications", sa.Column("needs_action", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Hali bajarilmagan ishlar: hujjat holati xabar yuborilgandagi holatda turibdi.
    for kind, state in (("ariza_submitted", "submitted"), ("ariza_returned", "returned"), ("ariza_ready_to_score", "verified")):
        op.execute(sa.text(
            "UPDATE notifications n SET needs_action = true FROM arizalar a "
            "WHERE n.kind = :kind AND a.id = NULLIF(substring(n.href from 'ariza=([0-9]+)'), '')::int "
            "AND a.status::text = :state AND a.deleted_at IS NULL"
        ).bindparams(kind=kind, state=state))
    op.execute(
        "UPDATE notifications n SET needs_action = true, href = '/dashboard/acts?act=' || c.id FROM correction_acts c "
        "WHERE n.kind = 'act_requested' AND n.params->>'number' = c.number AND c.status::text = 'pending'"
    )


def downgrade() -> None:
    op.drop_column("notifications", "needs_action")
