# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Doppeltes erkennen: Teilrechnungen (PDF mit mehreren Rechnungen, CSV mit einer), beim ersten Import ignorierte
Karten; Prüfung des Bestands (werkzeuge/importe_pruefen.py); Parser melden Unlesbares, statt es umzubuchen."""
from decimal import Decimal as D
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import Gebuehr, KennungTyp, Ladekarte, Ladevorgang, Msp
from app.parsers import PARSER, basis, enbw, enbw_csv, linz_ag
from app.services.importe import KartenEntscheidung, bestaetigen, hochladen, vorschau_berechnen
from tests.test_import import CSV
from werkzeuge import importe_pruefen

FIXTURES = Path(__file__).parent / "fixtures"


def _text(name: str) -> str:
    return (FIXTURES / name).read_text()


def _importieren(db, monkeypatch, name: str, nummer: str, gebuehren: list[basis.Gebuehr]):
    ergebnis = basis.Ergebnis(rechnung=basis.Rechnung(nummer=nummer), gebuehren=gebuehren)
    monkeypatch.setattr(PARSER["salzburg_ag"], "parsen_datei", lambda *_: ergebnis)
    imp = hochladen(db, name, name.encode())
    imp.parser_key, imp.msp_id = "salzburg_ag", db.scalar(select(Msp.id).where(Msp.parser_key == "salzburg_ag"))
    vs = vorschau_berechnen(db, imp)
    bestaetigen(db, imp, {})
    return imp, vs


PDF = [("Grundgebühr", D("5.00"), "60000002"), ("Grundgebühr", D("7.00"), "60000003")]


@pytest.mark.parametrize("zuerst_pdf, summe", [(True, D("12.00")), (False, D("12.00"))])
def test_teilrechnungen(db, monkeypatch, zuerst_pdf, summe):
    pdf = ("pdf.csv", "60000002, 60000003", [basis.Gebuehr(b, n, rechnung=r) for b, n, r in PDF])
    csv = ("csv.csv", "60000002", [basis.Gebuehr("nicht aufgeschlüsselt", D("5.00"))])
    erste, zweite = (pdf, csv) if zuerst_pdf else (csv, pdf)
    _importieren(db, monkeypatch, *erste)
    _, vs = _importieren(db, monkeypatch, *zweite)
    assert any("Rechnung 60000002 wurde bereits" in w for w in vs.warnungen)
    assert db.scalar(select(func.sum(Gebuehr.betrag_netto))) == summe  # 5,00 nur einmal, 7,00 nicht verloren


def test_salzburg_gebuehren_tragen_ihre_rechnung():
    from app.parsers.salzburg_ag import parsen_text
    e = parsen_text(_text("salzburg_ag_beispiel.txt"))
    assert e.gebuehren and {g.rechnung for g in e.gebuehren} <= basis.nummern(e.rechnung.nummer)


def test_ignorierte_karte_spaeter_angelegt(db):
    erster = hochladen(db, "eins.csv", CSV)
    kennungen = [k.kennung for k in vorschau_berechnen(db, erster).unbekannte_karten]
    bestaetigen(db, erster, {k: KartenEntscheidung(anlegen=False) for k in kennungen})
    anzahl = db.scalar(select(func.count()).select_from(Ladevorgang))
    db.add_all([Ladekarte(msp_id=erster.msp_id, kennung=k, kennung_typ=KennungTyp.kartenlabel) for k in kennungen])
    db.flush()
    zweiter = hochladen(db, "zwei.csv", CSV + b"\n")
    for v in db.scalars(select(Ladevorgang)):
        v.externe_id = None
    db.flush()
    ohne_id = PARSER["hastobe_csv"].parsen_datei
    vs = vorschau_berechnen(db, zweiter)
    assert ohne_id and all(x.duplikat for x in vs.vorgaenge if x.v.externe_id is None)
    from app.services.importe import _ist_duplikat
    for x in vs.vorgaenge:
        x.v.externe_id = None
        assert _ist_duplikat(db, zweiter.msp_id, x.v, x.karte)
    assert db.scalar(select(func.count()).select_from(Ladevorgang)) == anzahl


def test_bestand_pruefen(db, monkeypatch):
    assert importe_pruefen.pruefen(db) == []
    a, _ = _importieren(db, monkeypatch, "a.csv", "1, 2", [basis.Gebuehr("Ladevorgang AC 22", D("5"), rechnung="1")])
    b, _ = _importieren(db, monkeypatch, "b.csv", "9", [basis.Gebuehr("Grundgebühr", D("5"))])
    b.rechnungsnummer = "2"
    db.flush()
    hinweise = importe_pruefen.pruefen(db)
    assert f"Rechnung 2: Gebühren in mehreren Importen ({a.id}, {b.id})." in hinweise
    assert any("steckt ein Ladevorgang darin" in h for h in hinweise)


# ------------------------------------------------------------------ Parser: laut statt still

def test_linz_unlesbarer_ladevorgang():
    text = _text("linz_ag_beispiel.txt")
    assert linz_ag.parsen_text(text.replace("160 MIN", "1.160 MIN")).vorgaenge[0].ende.hour == 3  # Tausenderpunkt
    with pytest.raises(basis.ParserFehler, match="Position 000010"):
        linz_ag.parsen_text(text.replace("160 MIN", "160 Minuten"))


def test_enbw_verschmolzene_und_unvollstaendige_vorgaenge():
    text = _text("enbw_beispiel.txt")
    assert not any("nicht erkannt" in w for w in enbw.parsen_text(text).warnungen)
    with pytest.raises(basis.ParserFehler, match="Mehrere Ladevorgänge"):  # zweite Kopfzeile nicht lesbar
        enbw.parsen_text(text.replace("2 31.10.2026 Probeweg", "31.10.2026 Probeweg"))
    e = enbw.parsen_text(text.replace("1 28.10.2026 Teststraße", "28.10.2026 Teststraße"))
    assert any("1 von 2 Ladevorgängen nicht erkannt" in w for w in e.warnungen)
    e = enbw.parsen_text(text.replace("Ladeende: 28.10.2026 13:13:28", "").replace("37,00 kWh", "37 kWh")
                         .replace("37,003 kWh", "37 kWh"))
    assert any("Energiemenge nicht gefunden" in w for w in e.warnungen)
    assert any("Ladeende nicht gefunden" in w for w in e.warnungen)


def test_enbw_csv_umbenannte_betragsspalte(tmp_path):
    pfad = tmp_path / "x.csv"
    pfad.write_text(_text("enbw_beispiel.csv").replace("Energiekosten Netto (Euro)", "Energiekosten netto"))
    with pytest.raises(basis.ParserFehler, match="Spalten fehlen: Energiekosten Netto"):
        enbw_csv.parsen(pfad)
    pfad.write_text(_text("enbw_beispiel.csv").replace("Energiekosten Brutto (Euro)", "Energiekosten brutto"))
    assert enbw_csv.parsen(pfad).vorgaenge[0].ust_betrag is None  # geschätzt statt negativ


def test_negative_kwh():
    from app.parsers import dcs
    text = _text("dcs_beispiel.txt")
    e = dcs.parsen_text(text.replace("11,000 kWh DC 6,4481 EUR 6,4481 EUR 6,4481", "-11,000 kWh DC -6,4481 EUR -6,4481 EUR -6,4481"))
    assert [v.kwh for v in e.vorgaenge if v.kwh < 0] == [D("-11.000")]
    e = enbw.parsen_text(_text("enbw_beispiel.txt").replace("37,00 kWh", "-37,00 kWh").replace("37,003 kWh", "-37,003 kWh"))
    assert e.vorgaenge[0].kwh < 0


def test_shell_dezimalkomma():
    from app.parsers import shell_recharge
    assert shell_recharge._zahl("1,234.50") == D("1234.50") and shell_recharge._zahl("-3.46") == D("-3.46")
    with pytest.raises(ValueError, match="Dezimalkomma"):
        shell_recharge._zahl("3,46")


def test_salzburg_csv_zeitumstellung():
    """25.10.2026, 3 Uhr Sommerzeit → 2 Uhr: Dauer bleibt richtig, das Ende liegt nicht vor dem Beginn."""
    from app.parsers.salzburg_ag_csv import _ende, _zeit
    beginn, ende = "2026-10-25T00:50:00+00:00", "2026-10-25T01:20:00+00:00"
    assert (_ende(beginn, ende) - _zeit(beginn)).total_seconds() == 30 * 60
    assert _ende("2026-10-14T07:02:00+00:00", "2026-10-14T07:47:13+00:00") == _zeit("2026-10-14T07:47:13+00:00")


def test_storno_mit_gleicher_kennung(db, monkeypatch):
    from datetime import datetime
    def vorgang(kosten):
        return basis.Vorgang(kartenkennung=None, kennung_typ=KennungTyp.kartennummer, start=datetime(2026, 9, 1, 8),
                             ende=datetime(2026, 9, 1, 9), kwh=D(10), kosten_netto=D(kosten), externe_id="S-1")
    for name, kosten in (("s1.csv", "5"), ("s2.csv", "-5")):
        e = basis.Ergebnis(rechnung=basis.Rechnung(nummer=name), vorgaenge=[vorgang(kosten)])
        monkeypatch.setattr(PARSER["salzburg_ag"], "parsen_datei", lambda *_, e=e: e)
        imp = hochladen(db, name, name.encode())
        imp.parser_key, imp.msp_id = "salzburg_ag", db.scalar(select(Msp.id).where(Msp.parser_key == "salzburg_ag"))
        vs = vorschau_berechnen(db, imp)
        bestaetigen(db, imp, {})
    assert any("Storno oder Gutschrift" in w for w in vs.warnungen)
