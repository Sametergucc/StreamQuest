"""Record the streamer's decision on a community pick."""

import sqlalchemy as sa
from alembic import op

revision = "0007_broadcast_decisions"
down_revision = "0006_broadcast_challenges"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("broadcast_challenges", sa.Column("decision", sa.String(10)))
    op.create_check_constraint(
        "ck_broadcast_challenge_decision", "broadcast_challenges",
        "decision IS NULL OR (selected AND decision IN ('accepted', 'declined'))",
    )


def downgrade():
    op.drop_constraint("ck_broadcast_challenge_decision", "broadcast_challenges", type_="check")
    op.drop_column("broadcast_challenges", "decision")
