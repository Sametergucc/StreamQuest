"""Phase 4 voting, events and chain action tracking."""

from alembic import op
import sqlalchemy as sa


revision = "0002_community"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("streams", sa.Column("version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("quests", sa.Column("voting_round_id", sa.String(length=36), nullable=True))
    op.add_column("quests", sa.Column("first_funded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "quests", sa.Column("funding_deadline", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "quests", sa.Column("selection_deadline", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "quests", sa.Column("acceptance_deadline", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "quests",
        sa.Column(
            "refund_transition_pending", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.create_unique_constraint("uq_quests_id_stream_id", "quests", ["id", "stream_id"])

    op.create_table(
        "voting_rounds",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("stream_id", sa.String(length=36), sa.ForeignKey("streams.id"), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "winning_quest_id", sa.String(length=36), sa.ForeignKey("quests.id"), nullable=True
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("status IN ('open','closed','empty')", name="ck_voting_rounds_status"),
        sa.UniqueConstraint("id", "stream_id", name="uq_voting_rounds_id_stream_id"),
    )
    op.create_index("ix_voting_rounds_stream_id", "voting_rounds", ["stream_id"])
    op.create_index(
        "uq_voting_rounds_open_stream",
        "voting_rounds",
        ["stream_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )
    op.create_foreign_key(
        "fk_quests_voting_round_id", "quests", "voting_rounds", ["voting_round_id"], ["id"]
    )

    op.create_table(
        "votes",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("voting_round_id", sa.String(length=36), nullable=False),
        sa.Column("stream_id", sa.String(length=36), nullable=False),
        sa.Column("quest_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("voting_round_id", "user_id", name="uq_votes_round_user"),
        sa.ForeignKeyConstraint(
            ["voting_round_id", "stream_id"],
            ["voting_rounds.id", "voting_rounds.stream_id"],
            name="fk_votes_round_stream",
        ),
        sa.ForeignKeyConstraint(
            ["quest_id", "stream_id"],
            ["quests.id", "quests.stream_id"],
            name="fk_votes_quest_stream",
        ),
    )
    op.create_index("ix_votes_round_quest", "votes", ["voting_round_id", "quest_id"])

    op.create_table(
        "room_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("stream_id", sa.String(length=36), sa.ForeignKey("streams.id"), nullable=False),
        sa.Column("quest_id", sa.String(length=36), sa.ForeignKey("quests.id"), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("stream_id", "version", name="uq_room_events_stream_version"),
    )
    op.create_index("ix_room_events_stream_id", "room_events", ["stream_id"])

    op.create_table(
        "chain_actions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("quest_id", sa.String(length=36), sa.ForeignKey("quests.id"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("signature", sa.String(length=88), nullable=False, unique=True),
        sa.Column("slot", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("chain_actions")
    op.drop_index("ix_room_events_stream_id", table_name="room_events")
    op.drop_table("room_events")
    op.drop_index("ix_votes_round_quest", table_name="votes")
    op.drop_table("votes")
    op.drop_constraint("fk_quests_voting_round_id", "quests", type_="foreignkey")
    op.drop_index("uq_voting_rounds_open_stream", table_name="voting_rounds")
    op.drop_index("ix_voting_rounds_stream_id", table_name="voting_rounds")
    op.drop_table("voting_rounds")
    op.drop_constraint("uq_quests_id_stream_id", "quests", type_="unique")
    for name in (
        "refund_transition_pending",
        "acceptance_deadline",
        "selection_deadline",
        "funding_deadline",
        "first_funded_at",
        "voting_round_id",
    ):
        op.drop_column("quests", name)
    op.drop_column("streams", "version")
