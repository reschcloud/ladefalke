# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Vorsteuerabzug je Unternehmen statt je Fahrzeug (ADR 0025): Spalte fahrzeug.vorsteuer_prozent entfällt, die
Einstellung „vorsteuer_standard“ heißt jetzt „vorsteuer_prozent“ und gilt für alle Posten

Haben alle Fahrzeuge denselben Wert und ist keine Einstellung gespeichert, wird dieser Wert übernommen. Abweichende
Werte je Fahrzeug lassen sich nicht übertragen – CHANGELOG „Beim Update beachten“.

Revision ID: 0040
Revises: 0039
Erstellt: 2026-12-01
"""
import sqlalchemy as sa
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("UPDATE einstellung SET schluessel = 'vorsteuer_prozent' "
                         "WHERE schluessel = 'vorsteuer_standard'"))
    werte = conn.execute(sa.text("SELECT DISTINCT vorsteuer_prozent FROM fahrzeug")).scalars().all()
    gespeichert = conn.execute(sa.text("SELECT 1 FROM einstellung WHERE schluessel = 'vorsteuer_prozent'")).first()
    if len(werte) == 1 and werte[0] != 100 and gespeichert is None:
        conn.execute(sa.text("INSERT INTO einstellung (schluessel, wert) VALUES ('vorsteuer_prozent', :w)"),
                     {"w": str(werte[0])})
    op.drop_column("fahrzeug", "vorsteuer_prozent")


def downgrade() -> None:
    op.add_column("fahrzeug", sa.Column("vorsteuer_prozent", sa.Numeric(5, 2), nullable=False, server_default="100"))
    op.execute("UPDATE einstellung SET schluessel = 'vorsteuer_standard' WHERE schluessel = 'vorsteuer_prozent'")
