"""Barcha a/b/c/d bandchalari tavsiyaga aylanadi: hujjat har bandga bitta umumiy yuklanadi

0032 faqat 1-bandni (o'quv kontentlari) o'zgartirgan edi. Endi hujjat yuklanadigan har bir bandning
bandchalari (HEMIS faolligi, malaka oshirish, xorijiy faoliyat, ilmiy nashrlar, dissertatsiya, mablag',
mukofotlar, abituriyent jalb qilish) `kpi_indicators.description`ga tavsiya qatorlari bo'lib yoziladi
(har qatorda Nizomdagi ball). Bandchaga yuklangan hujjatlar bandning o'ziga o'tadi, qo'yilgan ballar
o'zgarmaydi. Ish reja qatorlari umumiy kalitga ("publications.scopus" -> "publications") o'tadi.

Rahbariyat tavsiya ballari (rektor va 3 prorektor, `leadership`) hujjat emas - ular avvalgidek qoladi.

Revision ID: 0034
Revises: 0033
"""

import sqlalchemy as sa

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

PREFIXES = ("hemis_activity", "qualification", "foreign", "publications", "dissertation", "funding", "awards", "admission")


def _points(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def upgrade() -> None:
    conn = op.get_bind()
    indicators = conn.execute(sa.text(
        "SELECT DISTINCT i.id, i.description FROM kpi_indicators i "
        "JOIN kpi_indicator_sub_items s ON s.kpi_indicator_id = i.id "
        "WHERE i.key IS NULL OR i.key <> 'leadership'"
    )).all()
    for indicator in indicators:
        subs = conn.execute(sa.text(
            "SELECT id, letter, label, max_score FROM kpi_indicator_sub_items WHERE kpi_indicator_id = :i ORDER BY order_index, id"
        ), {"i": indicator.id}).all()
        lines = [f"{s.letter}) {s.label} - {_points(s.max_score)} ballgacha" if s.letter else s.label for s in subs]
        if indicator.description:
            lines = [indicator.description, *lines]
        ids = [s.id for s in subs]
        conn.execute(
            sa.text("UPDATE arizalar SET sub_item_id = NULL WHERE sub_item_id IN :ids").bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        )
        conn.execute(
            sa.text("DELETE FROM kpi_indicator_sub_items WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        )
        conn.execute(sa.text("UPDATE kpi_indicators SET description = :d WHERE id = :i"), {"d": "\n".join(lines), "i": indicator.id})
    for prefix in PREFIXES:
        conn.execute(sa.text("UPDATE work_plan_items SET kpi_key = :p WHERE kpi_key LIKE :like"), {"p": prefix, "like": f"{prefix}.%"})


def downgrade() -> None:
    # Ma'lumot ko'chirish: qaysi hujjat qaysi bandchaga tegishli bo'lgani saqlanmaydi, orqaga qaytarilmaydi.
    pass
