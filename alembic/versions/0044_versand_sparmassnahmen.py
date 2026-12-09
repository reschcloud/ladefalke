# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Versandart „sparmassnahmen“: Report „Sparmaßnahmen“ (Top 10, services/sparpotenzial.py) per Mail

Revision ID: 0044
Revises: 0043
Erstellt: 2026-12-09
"""
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None

ALT = "art IN ('fahrer', 'zusammenfassung', 'aufgaben', 'karten_cpo', 'flottenbilanz', 'zuordnungen', 'fristen', 'server')"
NEU = ("art IN ('fahrer', 'zusammenfassung', 'aufgaben', 'karten_cpo', 'sparmassnahmen', 'flottenbilanz', 'zuordnungen', "
       "'fristen', 'server')")


def upgrade() -> None:
    op.drop_constraint("ck_report_versand_art", "report_versand", type_="check")
    op.create_check_constraint("ck_report_versand_art", "report_versand", NEU)


def downgrade() -> None:
    op.execute("DELETE FROM report_versand WHERE art = 'sparmassnahmen'")
    op.drop_constraint("ck_report_versand_art", "report_versand", type_="check")
    op.create_check_constraint("ck_report_versand_art", "report_versand", ALT)
