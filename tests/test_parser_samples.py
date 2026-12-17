# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Alle Beispieldateien in samples/ (nicht im Git, echte Personendaten) gegen alle Parser.

Jede neue Rechnung, die in samples/ abgelegt wird, ist damit ohne eigenen Test geprüft: genau ein Parser erkennt sie
und liest sie ohne Fehler, mit mindestens einem Ladevorgang oder einer Gebühr. Ob die Beträge stimmen, prüfen die
Tests je Parser. Testnamen und Meldungen nennen nur den Anfang der SHA-256-Prüfsumme, nie den Dateinamen (der
enthält Rechnungs- und Kundennummern).
"""
import hashlib

import pytest

from app.parsers import PARSER, passende_parser
from tests.beispiele import SAMPLES

ENDUNGEN = {".pdf", ".csv"}


def _beispiele() -> list:
    if not SAMPLES.is_dir():
        return []
    return [pytest.param(p, id=hashlib.sha256(p.read_bytes()).hexdigest()[:12])
            for p in sorted(SAMPLES.iterdir()) if p.is_file() and p.suffix.lower() in ENDUNGEN]


BEISPIELE = _beispiele()


@pytest.mark.skipif(not BEISPIELE, reason="keine Beispieldateien vorhanden (samples/ ist nicht im Git)")
@pytest.mark.parametrize("pfad", BEISPIELE or [None])
def test_beispieldatei_erkannt_und_gelesen(pfad):
    passend = passende_parser(pfad)
    assert len(passend) == 1, f"erwartet genau einen Parser, erkannt von: {passend or 'keinem'}"
    e = PARSER[passend[0]].parsen(pfad)
    assert e.vorgaenge or e.gebuehren, "weder Ladevorgänge noch Gebühren gelesen"
    if passend[0] == "dcs":  # Ladepunkte haben die Form einer Vertragsnummer: nie als Vertrag lesen, nie im Standort
        assert not [v for v in e.vorgaenge if "hh:mm" in (v.kartenbezeichnung or "")], "Ladepunkt als Vertrag gelesen"
        assert not [v for v in e.vorgaenge if "*" in (v.standort or "")], "Ladepunkt im Standort"
