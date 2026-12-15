"""Nizom rebuild: two annex tables, verify->score workflow, acts, sessions, HEMIS teaching data

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-14

Eski (Nizomga mos kelmaydigan) shablonlar o'chirilmaydi - arxivga (is_active=false)
o'tadi, ular bo'yicha arizalar va natijalar tarix sifatida qoladi. Nizomning ikki
jadvali ilova ishga tushganda app/services/nizom_templates.py tomonidan yaratiladi.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: Union[str, None] = "0024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'quality_control'")
        op.execute("ALTER TYPE force_majeure_category ADD VALUE IF NOT EXISTS 'international_restriction'")
        op.execute("ALTER TYPE correction_plan_stage ADD VALUE IF NOT EXISTS 'individual_plan' BEFORE 'load_reduction'")

    # --- shablonlar
    op.add_column("kpi_templates", sa.Column("track", sa.String(20), nullable=True))
    op.create_unique_constraint("uq_kpi_templates_track_year", "kpi_templates", ["track", "academic_year"])
    op.execute("UPDATE kpi_templates SET is_active = false")
    op.add_column("kpi_categories", sa.Column("code", sa.String(30), nullable=True))
    op.add_column("kpi_indicators", sa.Column("number", sa.String(10), nullable=True))
    op.add_column("kpi_indicators", sa.Column("key", sa.String(50), nullable=True))
    op.alter_column("kpi_indicators", "name", type_=sa.Text(), existing_nullable=False)
    op.alter_column("kpi_indicators", "allow_coauthors", new_column_name="split_by_authors")
    op.add_column("kpi_indicator_sub_items", sa.Column("letter", sa.String(5), nullable=True))
    op.add_column("kpi_indicator_sub_items", sa.Column("key", sa.String(60), nullable=True))
    op.add_column("kpi_indicator_sub_items", sa.Column("per_author_cap", sa.Float(), nullable=True))
    op.alter_column("kpi_indicator_sub_items", "label", type_=sa.Text(), existing_nullable=False)

    # --- mas'ullar: shablon kategoriyasiga emas, yo'nalish kodiga biriktiriladi
    op.create_table(
        "category_responsibles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("category_code", sa.String(30), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.UniqueConstraint("category_code", "user_id"),
    )
    op.execute(
        """
        INSERT INTO category_responsibles (category_code, user_id)
        SELECT DISTINCT
            CASE
                WHEN c.name ILIKE 'Ilmiy%' THEN 'science'
                WHEN c.name ILIKE 'O%quv%' THEN 'methodical'
                WHEN c.name ILIKE 'Ma%naviy%' OR c.name ILIKE 'Ijtimoiy%' THEN 'social'
                ELSE 'international'
            END,
            r.user_id
        FROM category_reviewers r JOIN kpi_categories c ON c.id = r.kpi_category_id
        WHERE NOT c.is_bonus_category
          AND (c.name ILIKE 'Ilmiy%' OR c.name ILIKE 'O%quv%' OR c.name ILIKE 'Ma%naviy%'
               OR c.name ILIKE 'Ijtimoiy%' OR c.name ILIKE 'Xalqaro%')
        """
    )
    # Asosiy yo'nalishlarni yakuniy tasdiqlagan bo'lim xodimi endi ta'lim sifati nazorati rolida ball qo'yadi.
    op.execute(
        """
        UPDATE users SET role = 'quality_control'
        WHERE role = 'manager' AND id IN (
            SELECT a.user_id FROM category_head_approvers a
            JOIN kpi_categories c ON c.id = a.kpi_category_id WHERE NOT c.is_bonus_category
        )
        """
    )
    op.drop_table("category_reviewers")
    op.drop_table("category_head_approvers")
    op.drop_table("category_rank_overrides")
    op.drop_table("indicator_rank_overrides")
    op.drop_column("kpi_categories", "requires_kafedra_endorsement")
    op.drop_column("kpi_categories", "requires_head_approval")

    # --- arizalar
    op.add_column("arizalar", sa.Column("sub_item_id", sa.Integer(), sa.ForeignKey("kpi_indicator_sub_items.id"), nullable=True))
    op.add_column("arizalar", sa.Column("title", sa.String(500), nullable=False, server_default=""))
    op.add_column("arizalar", sa.Column("link_url", sa.String(1000), nullable=True))
    op.add_column("arizalar", sa.Column("authors_count", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("arizalar", sa.Column("co_authors", sa.Text(), nullable=True))
    op.add_column("arizalar", sa.Column("raw_score", sa.Float(), nullable=True))
    op.add_column("arizalar", sa.Column("scored_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True))
    op.add_column("arizalar", sa.Column("scorer_comment", sa.Text(), nullable=True))
    op.add_column("arizalar", sa.Column("scored_at", TZ, nullable=True))
    op.execute(
        """
        UPDATE arizalar a SET
            authors_count = 1 + s.n, co_authors = s.names
        FROM (
            SELECT ca.ariza_id, count(*) n,
                   string_agg(coalesce(ca.co_author_name, u.full_name), ', ') names
            FROM ariza_co_authors ca LEFT JOIN users u ON u.id = ca.co_author_user_id
            GROUP BY ca.ariza_id
        ) s WHERE s.ariza_id = a.id
        """
    )
    op.execute(
        "UPDATE arizalar SET raw_score = awarded_score, scored_by_id = coalesce(head_approved_by_id, reviewer_id), "
        "scored_at = coalesce(head_approved_at, reviewed_at) WHERE awarded_score IS NOT NULL"
    )
    op.execute("ALTER TABLE arizalar ALTER COLUMN status DROP DEFAULT")
    op.execute("ALTER TYPE ariza_status RENAME TO ariza_status_old")
    op.execute("CREATE TYPE ariza_status AS ENUM ('submitted', 'returned', 'verified', 'scored')")
    op.execute(
        """
        ALTER TABLE arizalar ALTER COLUMN status TYPE ariza_status USING (
            CASE status::text
                WHEN 'kafedra_endorsed' THEN 'submitted'
                WHEN 'pending_head_approval' THEN 'verified'
                WHEN 'approved' THEN 'scored'
                WHEN 'rejected' THEN 'returned'
                ELSE status::text
            END
        )::ariza_status
        """
    )
    op.execute("DROP TYPE ariza_status_old")
    op.drop_table("ariza_co_authors")
    for column in ("endorsed_by_id", "endorsed_at", "head_approved_by_id", "head_approved_at"):
        op.drop_column("arizalar", column)
    for column in ("user_id", "kpi_indicator_id", "sub_item_id", "period", "status"):
        op.create_index(f"ix_arizalar_{column}", "arizalar", [column])

    op.add_column("ariza_files", sa.Column("content_type", sa.String(100), nullable=True))
    op.add_column("ariza_files", sa.Column("size_bytes", sa.Integer(), nullable=True))
    op.add_column("ariza_files", sa.Column("sha256", sa.String(64), nullable=True))
    op.add_column("ariza_files", sa.Column("removed_at", TZ, nullable=True))
    op.create_index("ix_ariza_files_sha256", "ariza_files", ["sha256"])

    op.create_table(
        "ariza_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ariza_id", sa.Integer(), sa.ForeignKey("arizalar.id"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("created_at", TZ, server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ariza_events_ariza_id", "ariza_events", ["ariza_id"])

    # --- natija: bitta o'qituvchi + davr = bitta qator (hisoblab chiqariladigan jamlanma)
    op.execute(
        "DELETE FROM kpi_results a USING kpi_results b WHERE a.user_id = b.user_id AND a.period = b.period "
        "AND (a.status::text, -a.id) > (b.status::text, -b.id)"
    )
    op.drop_constraint("uq_kpi_results_user_period_template", "kpi_results", type_="unique")
    op.create_unique_constraint("uq_kpi_results_user_period", "kpi_results", ["user_id", "period"])
    op.add_column("kpi_results", sa.Column("approval_comment", sa.Text(), nullable=True))
    op.add_column("correction_plans", sa.Column("resolution_comment", sa.Text(), nullable=True))
    op.add_column("force_majeure_declarations", sa.Column("expected_end_date", sa.Date(), nullable=True))
    op.add_column("force_majeure_declarations", sa.Column("document_path", sa.String(500), nullable=True))
    op.add_column("force_majeure_declarations", sa.Column("document_name", sa.String(255), nullable=True))
    op.add_column("force_majeure_declarations", sa.Column("decision_comment", sa.Text(), nullable=True))

    # --- rahbariyat tavsiyasi
    op.create_table(
        "leader_recommendations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("period", sa.String(9), nullable=False),
        sa.Column("slot", sa.String(50), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("given_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("given_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "period", "slot"),
        sa.CheckConstraint("score >= 0 AND score <= 2.5", name="ck_leader_recommendation_score"),
    )
    op.create_index("ix_leader_recommendations_user_id", "leader_recommendations", ["user_id"])
    op.add_column("period_deadlines", sa.Column("recommendation_from", sa.Date(), nullable=True))
    op.add_column("period_deadlines", sa.Column("recommendation_until", sa.Date(), nullable=True))

    # --- aktlar
    op.create_table(
        "correction_acts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("number", sa.String(30), unique=True, nullable=True),
        sa.Column("ariza_id", sa.Integer(), sa.ForeignKey("arizalar.id"), nullable=True),
        sa.Column("recommendation_id", sa.Integer(), sa.ForeignKey("leader_recommendations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.Enum("pending", "approved", "rejected", name="correction_act_status"), nullable=False),
        sa.Column("requested_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("requested_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.Column("decided_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", TZ, nullable=True),
        sa.Column("decision_comment", sa.Text(), nullable=True),
    )
    op.create_index("ix_correction_acts_ariza_id", "correction_acts", ["ariza_id"])
    # Bitta ariza/tavsiya bo'yicha bir vaqtda faqat bitta kutilayotgan akt.
    op.create_index("uq_pending_act_ariza", "correction_acts", ["ariza_id"], unique=True, postgresql_where=sa.text("status = 'pending' AND ariza_id IS NOT NULL"))
    op.create_index("uq_pending_act_rec", "correction_acts", ["recommendation_id"], unique=True, postgresql_where=sa.text("status = 'pending' AND recommendation_id IS NOT NULL"))

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(50), nullable=False),
        sa.Column("params", sa.JSON(), nullable=False),
        sa.Column("href", sa.String(300), nullable=True),
        sa.Column("created_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.Column("read_at", TZ, nullable=True),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

    # --- foydalanuvchi, HEMIS
    op.add_column("departments", sa.Column("hemis_id", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_departments_hemis_id", "departments", ["hemis_id"])
    op.create_table(
        "teaching_subjects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("education_year", sa.String(9), nullable=False),
        sa.Column("hemis_subject_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("code", sa.String(64), nullable=True),
        sa.Column("semester", sa.String(100), nullable=True),
        sa.Column("training_types", sa.JSON(), nullable=False),
        sa.Column("groups", sa.JSON(), nullable=False),
        sa.Column("lessons_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_teaching_subjects_user_id", "teaching_subjects", ["user_id"])
    false = sa.false()
    for column in (
        sa.Column("kpi_track", sa.String(20), nullable=True),
        sa.Column("track_locked", sa.Boolean(), nullable=False, server_default=false),
        sa.Column("is_teacher", sa.Boolean(), nullable=False, server_default=false),
        sa.Column("hemis_positions", sa.JSON(), nullable=True),
        sa.Column("hemis_sync_error", sa.String(300), nullable=True),
        sa.Column("failed_login_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", TZ, nullable=True),
        sa.Column("password_changed_at", TZ, nullable=True),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=false),
        sa.Column("totp_secret_enc", sa.String(300), nullable=True),
        sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=false),
        sa.Column("totp_last_step", sa.Integer(), nullable=True),
    ):
        op.add_column("users", column)
    op.execute("UPDATE users SET is_teacher = true WHERE kpi_template_id IS NOT NULL")

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(43), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("refresh_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("previous_refresh_hash", sa.String(64), nullable=True),
        sa.Column("rotated_at", TZ, nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(300), nullable=True),
        sa.Column("created_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", TZ, nullable=False),
        sa.Column("revoked_at", TZ, nullable=True),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_previous_refresh_hash", "user_sessions", ["previous_refresh_hash"])

    # --- audit: o'zgartirib va o'chirib bo'lmaydigan jurnal
    op.add_column("audit_log", sa.Column("ip_address", sa.String(64), nullable=True))
    op.add_column("audit_log", sa.Column("user_agent", sa.String(300), nullable=True))
    op.add_column("audit_log", sa.Column("details", sa.JSON(), nullable=True))
    op.execute(
        """
        CREATE FUNCTION forbid_log_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION '% jurnalini o''zgartirish taqiqlangan', TG_TABLE_NAME; END $$
        """
    )
    for table in ("audit_log", "ariza_events"):
        op.execute(
            f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION forbid_log_change()"
        )


def downgrade() -> None:
    # Eski mas'ul/tasdiqlovchi/hammuallif jadvallari va holatlar birlashtirilgan - ma'lumotni
    # yo'qotmasdan orqaga qaytarib bo'lmaydi. Orqaga qaytish: ops/restore.sh bilan zaxiradan.
    raise NotImplementedError("0025 orqaga qaytarilmaydi - zaxira nusxadan tiklang (ops/restore.sh)")
