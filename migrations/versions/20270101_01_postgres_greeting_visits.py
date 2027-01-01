"""Persist greeting visits and canonical greeting metadata.

Revision ID: 20270101_01
"""

import sqlalchemy as sa
from alembic import op


revision = "20270101_01"
down_revision = None
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _columns(table_name):
    return {column["name"] for column in _inspector().get_columns(table_name)}


def _indexes(table_name):
    return {index["name"] for index in _inspector().get_indexes(table_name)}


def _ensure_index(table_name, name, columns, unique=False):
    if name not in _indexes(table_name):
        op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    inspector = _inspector()
    tables = set(inspector.get_table_names())
    if "wishes" not in tables or "visitors" not in tables:
        raise RuntimeError(
            "The existing wishes and visitors tables must be present before "
            "applying this additive migration."
        )

    wish_columns = _columns("wishes")
    if "selected_card_number" not in wish_columns:
        op.add_column(
            "wishes",
            sa.Column("selected_card_number", sa.Integer(), nullable=True),
        )
    if "greeting_url" not in wish_columns:
        op.add_column(
            "wishes",
            sa.Column("greeting_url", sa.String(length=255), nullable=True),
        )
    op.get_bind().execute(sa.text(
        "UPDATE wishes "
        "SET greeting_url = '/w/' || public_id "
        "WHERE greeting_url IS NULL OR greeting_url = ''"
    ))

    tables = set(_inspector().get_table_names())
    if "greeting_requests" not in tables:
        op.create_table(
            "greeting_requests",
            sa.Column("request_id", sa.String(length=36), primary_key=True),
            sa.Column(
                "public_id",
                sa.String(length=32),
                sa.ForeignKey("wishes.public_id"),
                nullable=False,
                unique=True,
            ),
            sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )

    if "greeting_visits" not in tables:
        op.create_table(
            "greeting_visits",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("visit_id", sa.String(length=36), nullable=False),
            sa.Column("wish_id", sa.Integer(), nullable=False),
            sa.Column("visitor_id", sa.Integer(), nullable=True),
            sa.Column("visitor_session_id", sa.String(length=36), nullable=True),
            sa.Column(
                "visited_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column("device_type", sa.String(length=24), nullable=True),
            sa.Column("browser", sa.String(length=80), nullable=True),
            sa.Column("ip_address", sa.String(length=45), nullable=True),
            sa.Column("ip_consent_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["wish_id"], ["wishes.id"]),
            sa.ForeignKeyConstraint(["visitor_id"], ["visitors.id"]),
        )

    _ensure_index(
        "greeting_visits",
        "ix_greeting_visits_visit_id",
        ["visit_id"],
        unique=True,
    )
    _ensure_index(
        "greeting_visits",
        "ix_greeting_visits_wish_id",
        ["wish_id"],
    )
    _ensure_index(
        "greeting_visits",
        "ix_greeting_visits_visitor_id",
        ["visitor_id"],
    )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally irreversible to protect existing records."
    )
