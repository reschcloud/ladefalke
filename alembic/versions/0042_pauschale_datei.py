# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Pauschale: optionale PDF-Rechnung (nur abgelegt, nicht gelesen) – Originalname und Ablagename im Upload-Verzeichnis

Revision ID: 0042
Revises: 0041
Erstellt: 2026-12-01
"""
import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pauschale", sa.Column("datei_name", sa.String(300), nullable=True))
    op.add_column("pauschale", sa.Column("datei_pfad", sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column("pauschale", "datei_pfad")
    op.drop_column("pauschale", "datei_name")
