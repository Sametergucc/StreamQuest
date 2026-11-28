"""Record each quest's reward mint and the asset of each suggestion."""

import sqlalchemy as sa
from alembic import op

revision = "0009_reward_assets"
down_revision = "0008_challenge_rules"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("quests", sa.Column("reward_mint", sa.String(44)))
    op.add_column(
        "broadcast_challenges",
        sa.Column("suggested_reward_asset", sa.String(5), nullable=False, server_default="SQUSD"),
    )
    op.create_check_constraint(
        "ck_broadcast_challenge_reward_asset",
        "broadcast_challenges",
        "suggested_reward_asset IN ('SQUSD', 'SOL')",
    )


def downgrade():
    op.drop_constraint("ck_broadcast_challenge_reward_asset", "broadcast_challenges", type_="check")
    op.drop_column("broadcast_challenges", "suggested_reward_asset")
    op.drop_column("quests", "reward_mint")
