# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Einzelne Ladevorgänge von Hand den Gästen zuweisen (ADR 0037)

Revision ID: 0047
Revises: 0046
Erstellt: 2026-12-23
"""
import sqlalchemy as sa
from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ladevorgang", sa.Column("gast", sa.Boolean(), nullable=False, server_default="false"))


def downgrade() -> None:
    op.drop_column("ladevorgang", "gast")
