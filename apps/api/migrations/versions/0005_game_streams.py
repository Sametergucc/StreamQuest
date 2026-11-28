"""Game categories and external video sources for broadcast rooms."""

import sqlalchemy as sa
from alembic import op

revision = "0005_game_streams"
down_revision = "0004_verification"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("streams", sa.Column("game_slug", sa.String(24), nullable=False, server_default="gta5"))
    op.add_column("streams", sa.Column("video_provider", sa.String(10)))
    op.add_column("streams", sa.Column("video_id", sa.String(25)))
    op.create_check_constraint(
        "ck_streams_video_source", "streams",
        "(video_provider IS NULL AND video_id IS NULL) OR "
        "(video_provider IS NOT NULL AND video_provider IN ('twitch', 'youtube') AND video_id IS NOT NULL)",
    )
    op.create_index("ix_streams_game_status_created", "streams", ["game_slug", "status", "created_at", "id"])
    op.create_index(
        "uq_streams_open_per_game", "streams", ["streamer_id", "game_slug"], unique=True,
        postgresql_where=sa.text("status = 'live' AND video_id IS NOT NULL"),
    )


def downgrade():
    op.drop_index("uq_streams_open_per_game", table_name="streams")
    op.drop_index("ix_streams_game_status_created", table_name="streams")
    op.drop_constraint("ck_streams_video_source", "streams", type_="check")
    op.drop_column("streams", "video_id")
    op.drop_column("streams", "video_provider")
    op.drop_column("streams", "game_slug")
