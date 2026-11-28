"""Bounded gameplay evidence and verification jobs."""

from alembic import op
import sqlalchemy as sa


revision = "0004_verification"
down_revision = "0003_funding_slot"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "quests", sa.Column("game_slug", sa.String(24), nullable=False, server_default="gta5")
    )
    op.add_column(
        "quests", sa.Column("quest_type", sa.String(32), nullable=False, server_default="RACE_WIN")
    )
    op.add_column("quests", sa.Column("expected_player_name", sa.String(32), nullable=True))
    op.add_column(
        "quests", sa.Column("completion_deadline", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "quests", sa.Column("verification_deadline", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        "ck_quests_supported_verification",
        "quests",
        "game_slug = 'gta5' AND quest_type = 'RACE_WIN'",
    )
    op.create_table(
        "evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("quest_id", sa.String(36), sa.ForeignKey("quests.id"), nullable=False),
        sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("storage_key", sa.String(80), nullable=False, unique=True),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("content_type", sa.String(48), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("capture_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("capture_ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("size_bytes > 0"),
        sa.CheckConstraint("length(content_hash) = 64"),
        sa.UniqueConstraint("quest_id", name="uq_evidence_one_package_per_quest"),
    )
    op.create_index("ix_evidence_quest_id", "evidence", ["quest_id"])
    op.create_table(
        "verification_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("quest_id", sa.String(36), sa.ForeignKey("quests.id"), nullable=False),
        sa.Column(
            "evidence_id", sa.String(36), sa.ForeignKey("evidence.id"), nullable=False, unique=True
        ),
        sa.Column("status", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("adapter_version", sa.String(32), nullable=False),
        sa.Column("engine_version", sa.String(32), nullable=False),
        sa.Column("review_deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("chain_signature", sa.String(88), unique=True, nullable=True),
        sa.CheckConstraint(
            "status IN ('queued','processing','manual_review','decision_ready','completed','timed_out','error')",
            name="ck_verification_jobs_status",
        ),
        sa.CheckConstraint("attempts >= 0"),
        sa.CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 100)"),
    )
    op.create_index("ix_verification_jobs_quest_id", "verification_jobs", ["quest_id"])


def downgrade():
    op.drop_index("ix_verification_jobs_quest_id", table_name="verification_jobs")
    op.drop_table("verification_jobs")
    op.drop_index("ix_evidence_quest_id", table_name="evidence")
    op.drop_table("evidence")
    op.drop_constraint("ck_quests_supported_verification", "quests", type_="check")
    for column in (
        "verification_deadline",
        "completion_deadline",
        "expected_player_name",
        "quest_type",
        "game_slug",
    ):
        op.drop_column("quests", column)
