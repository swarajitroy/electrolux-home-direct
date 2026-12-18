"""notification_delivery: kind and body columns (FR-012).

Revision ID: 0002
Revises: 0001
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("notification_delivery") as batch_op:
        batch_op.add_column(sa.Column("kind", sa.String(length=16), nullable=False, server_default="reminder"))
        batch_op.add_column(sa.Column("body", sa.Text(), nullable=True))
        batch_op.create_check_constraint(
            op.f("ck_notification_delivery_kind_enum"), "kind IN ('reminder', 'eta', 'delayed', 'delivered')"
        )


def downgrade() -> None:
    with op.batch_alter_table("notification_delivery") as batch_op:
        batch_op.drop_constraint(op.f("ck_notification_delivery_kind_enum"), type_="check")
        batch_op.drop_column("body")
        batch_op.drop_column("kind")
