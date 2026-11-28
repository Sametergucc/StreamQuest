"""Community proposals and wallet votes for broadcast rooms."""

import sqlalchemy as sa
from alembic import op

revision = "0006_broadcast_challenges"
down_revision = "0005_game_streams"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "broadcast_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("stream_id", sa.String(36), sa.ForeignKey("streams.id"), nullable=False),
        sa.Column("creator_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("suggested_amount_base_units", sa.BigInteger()),
        sa.Column("selected", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("stream_id", "id", name="uq_broadcast_challenge_room_id"),
        sa.CheckConstraint(
            "suggested_amount_base_units IS NULL OR suggested_amount_base_units > 0",
            name="ck_broadcast_challenge_suggested_amount",
        ),
    )
    op.create_index("ix_broadcast_challenges_stream_id", "broadcast_challenges", ["stream_id"])
    op.create_index(
        "uq_broadcast_challenge_pick", "broadcast_challenges", ["stream_id"], unique=True,
        postgresql_where=sa.text("selected"),
    )
    op.create_table(
        "broadcast_challenge_votes",
        sa.Column("stream_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("challenge_id", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(
            ["stream_id", "challenge_id"],
            ["broadcast_challenges.stream_id", "broadcast_challenges.id"],
            name="fk_broadcast_challenge_vote_room",
        ),
    )
    op.create_index(
        "ix_broadcast_challenge_votes_challenge_id", "broadcast_challenge_votes", ["challenge_id"]
    )


def downgrade():
    op.drop_table("broadcast_challenge_votes")
    op.drop_table("broadcast_challenges")
