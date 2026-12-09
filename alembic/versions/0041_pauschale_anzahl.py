# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Pauschale: optionale Anzahl der Ladevorgänge im Monat (fließt in die Gesamt-Anzahl ein)

Revision ID: 0041
Revises: 0040
Erstellt: 2026-12-01
"""
import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pauschale", sa.Column("anzahl", sa.Integer(), nullable=True))
    op.create_check_constraint("ck_pauschale_anzahl", "pauschale", "anzahl IS NULL OR anzahl >= 0")


def downgrade() -> None:
    op.drop_constraint("ck_pauschale_anzahl", "pauschale", type_="check")
    op.drop_column("pauschale", "anzahl")
