"""Phase 2 foundation schema (frozen baseline)."""

from alembic import op
import sqlalchemy as sa


revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("wallet", sa.String(44), nullable=False, unique=True),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('viewer','streamer','admin')"),
    )
    op.create_table(
        "auth_nonces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("wallet", sa.String(44), nullable=False),
        sa.Column("challenge", sa.String(512), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_auth_nonces_wallet", "auth_nonces", ["wallet"])
    op.create_table(
        "login_sessions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "streams",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("streamer_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft','live','ended')"),
    )
    op.create_table(
        "quests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("stream_id", sa.String(36), sa.ForeignKey("streams.id"), nullable=False),
        sa.Column("creator_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("creator_wallet", sa.String(44), nullable=False),
        sa.Column("streamer_wallet", sa.String(44), nullable=False),
        sa.Column("quest_id", sa.BigInteger(), nullable=False),
        sa.Column("onchain_address", sa.String(44), nullable=False, unique=True),
        sa.Column("rules_hash", sa.String(64), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("total_base_units", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("creator_wallet", "quest_id"),
        sa.CheckConstraint("quest_id >= 0 AND total_base_units >= 0"),
        sa.CheckConstraint(
            "status IN ('draft','created','funded','selected','accepted','verified_success','refundable','paid','refunded')"
        ),
        sa.CheckConstraint("length(rules_hash) = 64"),
    )
    op.create_table(
        "funding_intents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("quest_id", sa.String(36), sa.ForeignKey("quests.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("signature", sa.String(88), unique=True),
        sa.CheckConstraint("amount > 0"),
    )
    op.create_table(
        "contributions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("quest_id", sa.String(36), sa.ForeignKey("quests.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("signature", sa.String(88), nullable=False),
        sa.Column("instruction_index", sa.Integer(), nullable=False),
        sa.Column("slot", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("signature", "instruction_index"),
        sa.CheckConstraint("amount > 0"),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("audit_logs")
    op.drop_table("contributions")
    op.drop_table("funding_intents")
    op.drop_table("quests")
    op.drop_table("streams")
    op.drop_table("login_sessions")
    op.drop_index("ix_auth_nonces_wallet", table_name="auth_nonces")
    op.drop_table("auth_nonces")
    op.drop_table("users")
