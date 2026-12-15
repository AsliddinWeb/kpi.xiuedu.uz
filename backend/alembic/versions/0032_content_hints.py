"""content: a/b/c/d bandchalari tavsiyaga aylanadi, hujjat bandga bitta umumiy yuklanadi

1-band (o'quv kontentlari) bandchalari alohida ballanmaydi: ular nima yuklash mumkinligi haqida
tavsiya bo'lib `kpi_indicators.description`ga yoziladi (har qator - bitta tavsiya). Avval bandchaga
yuklangan hujjatlar bandning o'ziga o'tadi, ish reja qatorlari ham umumiy "content" kalitiga.
Ball chegarasi o'zgarmaydi: band bo'yicha 5 ball.

Revision ID: 0032
Revises: 0031
"""

import sqlalchemy as sa

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

KEYS = ("content.syllabus", "content.video", "content.slides", "content.tests")


def upgrade() -> None:
    conn = op.get_bind()
    indicators = conn.execute(sa.text("SELECT id FROM kpi_indicators WHERE key = 'content'")).scalars().all()
    for indicator_id in indicators:
        subs = conn.execute(sa.text(
            "SELECT id, letter, label FROM kpi_indicator_sub_items WHERE kpi_indicator_id = :i ORDER BY order_index, id"
        ), {"i": indicator_id}).all()
        if not subs:
            continue
        hints = "\n".join(f"{s.letter}) {s.label}" if s.letter else s.label for s in subs)
        ids = [s.id for s in subs]
        conn.execute(
            sa.text("UPDATE arizalar SET sub_item_id = NULL WHERE sub_item_id IN :ids").bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        )
        conn.execute(
            sa.text("DELETE FROM kpi_indicator_sub_items WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        )
        conn.execute(sa.text("UPDATE kpi_indicators SET description = :d WHERE id = :i"), {"d": hints, "i": indicator_id})
    conn.execute(
        sa.text("UPDATE work_plan_items SET kpi_key = 'content' WHERE kpi_key IN :keys").bindparams(sa.bindparam("keys", expanding=True)),
        {"keys": list(KEYS)},
    )


def downgrade() -> None:
    # Ma'lumot ko'chirish: qaysi hujjat qaysi bandchaga tegishli bo'lgani saqlanmaydi, orqaga qaytarilmaydi.
    pass
