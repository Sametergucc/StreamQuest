"""Store rules for broadcast proposals and funded race quests."""

import sqlalchemy as sa
from alembic import op

revision = "0008_challenge_rules"
down_revision = "0007_broadcast_decisions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("broadcast_challenges", sa.Column("rules", sa.String(320)))
    op.add_column("quests", sa.Column("additional_rules", sa.String(320)))


def downgrade():
    op.drop_column("quests", "additional_rules")
    op.drop_column("broadcast_challenges", "rules")
