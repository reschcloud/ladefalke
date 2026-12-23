# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Bestand auf Folgen früherer Importfehler prüfen (behoben mit der Version, die dieses Werkzeug mitbringt). Liest nur,
ändert nichts.

    docker compose exec app python -m werkzeuge.importe_pruefen

Findet: Gebühren derselben Rechnung aus zwei Dateien (PDF und CSV), Ladevorgänge doppelt (Karte beim ersten Import
„ignoriert“), Ladevorgänge als Gebühr gebucht oder mit Kosten, aber ohne kWh. Beheben: betroffenen Import unter „Import“
löschen und die Datei neu hochladen.
"""
import sys
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Gebuehr, Import, ImportStatus, Ladevorgang
from app.parsers.basis import nummern


def pruefen(db: Session) -> list[str]:
    """Hinweise (Zeilen) mit Import-Nummern, ohne Personen- und Kartendaten."""
    hinweise = []
    mit_gebuehren = select(Gebuehr.import_id).where(Gebuehr.betrag_netto != 0)
    je_rechnung: dict[tuple, list[int]] = defaultdict(list)
    for imp in db.scalars(select(Import).where(Import.status == ImportStatus.abgeschlossen,
                                               Import.rechnungsnummer.is_not(None), Import.id.in_(mit_gebuehren))
                          .order_by(Import.id)):
        for nummer in nummern(imp.rechnungsnummer):
            je_rechnung[(imp.msp_id, nummer)].append(imp.id)
    for (_, nummer), ids in je_rechnung.items():
        if len(ids) > 1:
            hinweise.append(f"Rechnung {nummer}: Gebühren in mehreren Importen ({', '.join(map(str, ids))}).")

    for start, ids in db.execute(
            select(Ladevorgang.start, func.array_agg(Ladevorgang.import_id))
            .where(Ladevorgang.externe_id.is_(None), Ladevorgang.roh_kartenkennung.is_not(None))
            .group_by(Ladevorgang.msp_id, Ladevorgang.roh_kartenkennung, Ladevorgang.start, Ladevorgang.ende)
            .having(func.count(Ladevorgang.import_id.distinct()) > 1).order_by(Ladevorgang.start)):
        hinweise.append(f"Ladevorgang vom {start:%d.%m.%Y %H:%M} in mehreren Importen "
                        f"({', '.join(map(str, sorted(set(ids))))}).")

    for imp_id, bezeichnung in db.execute(select(Gebuehr.import_id, Gebuehr.bezeichnung).where(
            Gebuehr.bezeichnung.startswith("Ladevorgang") | Gebuehr.bezeichnung.startswith("Sonstige Positionen"))
            .order_by(Gebuehr.import_id)):
        hinweise.append(f"Import {imp_id}: Gebühr „{bezeichnung[:60]}“ – steckt ein Ladevorgang darin?")

    for imp_id, anzahl in db.execute(select(Ladevorgang.import_id, func.count()).where(
            Ladevorgang.kwh == 0, Ladevorgang.kosten_netto != 0).group_by(Ladevorgang.import_id)
            .order_by(Ladevorgang.import_id)):
        hinweise.append(f"Import {imp_id}: {anzahl} × Kosten ohne kWh.")
    return hinweise


def main() -> int:
    with SessionLocal() as db:
        hinweise = pruefen(db)
    print("\n".join(hinweise) if hinweise else "Nichts Auffälliges gefunden.")
    if hinweise:
        print("\nHinweise, keine sicheren Fehler: bitte den Import (/import/<Nummer>) mit der Rechnung vergleichen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
