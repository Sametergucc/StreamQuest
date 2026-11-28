"""Record the finalized slot of a quest's first funding transaction."""

from alembic import op
import sqlalchemy as sa


revision = "0003_funding_slot"
down_revision = "0002_community"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("quests", sa.Column("first_funding_slot", sa.BigInteger(), nullable=True))


def downgrade():
    op.drop_column("quests", "first_funding_slot")
