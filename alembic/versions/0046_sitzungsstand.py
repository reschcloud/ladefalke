# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Sitzungsstand je Benutzer:in: ein neues Passwort beendet alle bestehenden Sitzungen (ADR 0035)

Revision ID: 0046
Revises: 0045
Erstellt: 2026-12-23
"""
import sqlalchemy as sa
from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("benutzer", sa.Column("sitzungsstand", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("benutzer", "sitzungsstand")
