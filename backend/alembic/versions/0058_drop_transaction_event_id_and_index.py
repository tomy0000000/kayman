"""drop transaction event_id and index

Revision ID: 0058
Revises: 0057
Create Date: 2026-12-09 00:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column("transaction", "index")
    op.drop_column("transaction", "event_id")


def downgrade():
    op.add_column("transaction", sa.Column("event_id", sa.Integer(), nullable=True))
    op.add_column("transaction", sa.Column("index", sa.Integer(), nullable=True))
    # The old columns hold one event, so a split transaction keeps its first link
    op.execute(
        'UPDATE "transaction" t SET event_id = l.event_id, "index" = l."index" '
        "FROM (SELECT DISTINCT ON (transaction_id) transaction_id, event_id, "
        '"index" FROM transaction_event_link ORDER BY transaction_id, id) l '
        "WHERE l.transaction_id = t.id"
    )
