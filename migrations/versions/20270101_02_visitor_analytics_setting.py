"""Add persistent visitor analytics setting.

Revision ID: 20270101_02
"""

import sqlalchemy as sa
from alembic import op


revision = "20270101_02"
down_revision = "20270101_01"
branch_labels = None
depends_on = None


def upgrade():
    if "app_settings" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "app_settings",
            sa.Column("key", sa.String(length=80), primary_key=True),
            sa.Column("value", sa.String(length=32), nullable=False),
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally irreversible to protect application settings."
    )
