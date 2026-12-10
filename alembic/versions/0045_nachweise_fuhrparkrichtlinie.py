# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Nachweise: Führerscheinkontrollen und Kenntnisnahmen der Fuhrparkrichtlinie mit Fassungen und Zurücksetzen

- Tabelle fuehrerscheinkontrolle: je Kontrolle ein Eintrag; die bisherige letzte Kontrolle je Fahrer:in wird als
  Eintrag „übernommen“ angelegt (fahrer.fuehrerschein_kontrolle bleibt als nachgeführte letzte Kontrolle).
- Tabellen richtlinie_fassung, richtlinie_kenntnisnahme, richtlinie_reset; fahrer.richtlinie_kenntnisnahme.
- Versandart „nachweise“ (Report „Führerschein und Fuhrparkrichtlinie“).

Revision ID: 0045
Revises: 0044
Erstellt: 2026-12-10
"""
import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

ARTEN = ["fahrer", "zusammenfassung", "aufgaben", "karten_cpo", "sparmassnahmen", "flottenbilanz", "zuordnungen",
         "fristen", "server"]
ALT = "art IN (" + ", ".join(f"'{a}'" for a in ARTEN) + ")"
NEU = "art IN (" + ", ".join(f"'{a}'" for a in ARTEN + ["nachweise"]) + ")"
UEBERNOMMEN = "übernommen (Datum vor Version 1.30)"


def upgrade() -> None:
    op.add_column("fahrer", sa.Column("richtlinie_kenntnisnahme", sa.Date, nullable=True))
    op.create_table(
        "fuehrerscheinkontrolle",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("fahrer_id", sa.Integer, sa.ForeignKey("fahrer.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("datum", sa.Date, nullable=False),
        sa.Column("notiz", sa.String(200)),
        sa.Column("erfasst_am", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("erfasst_von", sa.String(200), nullable=False),
    )
    op.create_table(
        "richtlinie_fassung",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("bezeichnung", sa.String(200), nullable=False),
        sa.Column("gueltig_ab", sa.Date, nullable=False),
        sa.Column("dateiname", sa.String(300), nullable=False),
        sa.Column("datei_pfad", sa.String(100), nullable=False),
        sa.Column("hochgeladen_am", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("hochgeladen_von", sa.String(200), nullable=False),
    )
    op.create_table(
        "richtlinie_kenntnisnahme",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("fahrer_id", sa.Integer, sa.ForeignKey("fahrer.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("fassung_id", sa.Integer, sa.ForeignKey("richtlinie_fassung.id", ondelete="RESTRICT")),
        sa.Column("datum", sa.Date, nullable=False),
        sa.Column("notiz", sa.String(200)),
        sa.Column("erfasst_am", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("erfasst_von", sa.String(200), nullable=False),
    )
    op.create_table(
        "richtlinie_reset",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("datum", sa.Date, nullable=False),
        sa.Column("fassung_id", sa.Integer, sa.ForeignKey("richtlinie_fassung.id", ondelete="SET NULL")),
        sa.Column("grund", sa.String(200)),
        sa.Column("erfasst_am", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("erfasst_von", sa.String(200), nullable=False),
    )
    op.execute(sa.text("INSERT INTO fuehrerscheinkontrolle (fahrer_id, datum, erfasst_von) "
                       "SELECT id, fuehrerschein_kontrolle, :von FROM fahrer WHERE fuehrerschein_kontrolle IS NOT NULL")
               .bindparams(von=UEBERNOMMEN))
    op.drop_constraint("ck_report_versand_art", "report_versand", type_="check")
    op.create_check_constraint("ck_report_versand_art", "report_versand", NEU)


def downgrade() -> None:
    op.execute("DELETE FROM report_versand WHERE art = 'nachweise'")
    op.drop_constraint("ck_report_versand_art", "report_versand", type_="check")
    op.create_check_constraint("ck_report_versand_art", "report_versand", ALT)
    op.drop_table("richtlinie_reset")
    op.drop_table("richtlinie_kenntnisnahme")
    op.drop_table("richtlinie_fassung")
    op.drop_table("fuehrerscheinkontrolle")
    op.drop_column("fahrer", "richtlinie_kenntnisnahme")
