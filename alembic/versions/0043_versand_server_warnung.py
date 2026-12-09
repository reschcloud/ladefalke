# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Versandart „server“: Mail an die Admins, wenn Last oder Speicherplatz des Servers zu hoch sind (services/hostinfo.py)

Revision ID: 0043
Revises: 0042
Erstellt: 2026-12-02
"""
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None

ALT = "art IN ('fahrer', 'zusammenfassung', 'aufgaben', 'karten_cpo', 'flottenbilanz', 'zuordnungen', 'fristen')"
NEU = "art IN ('fahrer', 'zusammenfassung', 'aufgaben', 'karten_cpo', 'flottenbilanz', 'zuordnungen', 'fristen', 'server')"


def upgrade() -> None:
    op.drop_constraint("ck_report_versand_art", "report_versand", type_="check")
    op.create_check_constraint("ck_report_versand_art", "report_versand", NEU)


def downgrade() -> None:
    op.execute("DELETE FROM report_versand WHERE art = 'server'")
    op.drop_constraint("ck_report_versand_art", "report_versand", type_="check")
    op.create_check_constraint("ck_report_versand_art", "report_versand", ALT)
