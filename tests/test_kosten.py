# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Tatsächliche Kosten (services/kosten.py): netto + nicht abziehbare USt.; Vorsteuerabzug des Unternehmens nur für
inländische USt., ausländische zählt voll; USt. ohne Rechnungsangabe aus der Steuersatz-Tabelle geschätzt."""
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.models import Fahrzeug, Import, ImportStatus, Ladeart, Ladevorgang, Msp, Steuersatz, ZuordnungQuelle
from app.services import app_einstellungen, kosten
from app.services.auswertung import auswerten, zeitraum

SEP = "art=monat&jahr=2026&nr=9"


@pytest.fixture
def daten(db):
    msp = db.scalar(select(Msp).where(Msp.parser_key == "linz_ag"))
    imp = Import(dateiname="k.pdf", datei_pfad="k.pdf", datei_hash="k" * 64, msp_id=msp.id,
                 ladeart=Ladeart.oeffentlich, status=ImportStatus.abgeschlossen)
    voll, zweites = Fahrzeug(kennzeichen="K-VOLL 1"), Fahrzeug(kennzeichen="K-ZWEI 2")
    db.add_all([imp, voll, zweites])
    db.flush()

    def lv(fz, netto, tag=10, land="AT", **ust):
        v = Ladevorgang(import_id=imp.id, msp_id=msp.id, start=datetime(2026, 9, tag, 8), ende=datetime(2026, 9, tag, 9),
                        kwh=D(10), kosten_netto=D(netto), ladeart=Ladeart.oeffentlich, land=land,
                        fahrzeug_id=fz.id if fz else None,
                        zuordnung_quelle=ZuordnungQuelle.automatisch if fz else ZuordnungQuelle.keine, **ust)
        db.add(v)
        return v

    vorgaenge = {
        "voll": lv(voll, "10.00"),  # AT, USt. geschätzt 20 % = 2,00, voll abziehbar → 10,00
        "zweites": lv(zweites, "10.00"),  # → 10,00
        "ausland": lv(voll, "10.00", land="DE", ust_betrag=D("1.90"), ust_satz=D(19), ust_land="DE"),  # → 11,90
        "ohne": lv(None, "10.00"),  # ohne Fahrzeug: gleicher Abzug → 10,00
    }
    db.flush()
    return {"voll": voll, "zweites": zweites, **{f"v_{k}": v for k, v in vorgaenge.items()}}


def abzug_setzen(db, prozent: str) -> None:
    app_einstellungen.speichern(db, {"vorsteuer_prozent": prozent})
    kosten.neu_berechnen(db)
    db.flush()


def test_berechnen():
    k = kosten.Kontext("AT", D(100), {"AT": [(date(2020, 1, 1), D(20))],
                                      "DE": [(date(2020, 1, 1), D(19)), (date(2020, 7, 1), D(16)),
                                             (date(2021, 1, 1), D(19))]})
    tag = date(2026, 9, 1)
    assert kosten.berechnen(k, D(10), None, None, None, "AT", False, tag, D(100)).kosten == D(10)
    e = kosten.berechnen(k, D(10), None, None, None, "AT", False, tag, D(0))
    assert (e.kosten, e.ust, e.satz, e.land, e.geschaetzt, e.geschaetzt_in_kosten) == (D(12), D(2), D(20), "AT", True, D(2))
    assert kosten.berechnen(k, D(10), None, None, None, "AT", False, tag, D(50)).kosten == D(11)
    # ausländische USt. laut Rechnung: zählt voll, auch bei 100 % Vorsteuerabzug
    e = kosten.berechnen(k, D(10), D("1.90"), D(19), "DE", "DE", False, tag, D(100))
    assert (e.kosten, e.geschaetzt, e.abzug) == (D("11.90"), False, D(0))
    # geschätzt mit dem Satz am Tag der Ladung (DE 16 % im 2. Halbjahr 2020)
    assert kosten.berechnen(k, D(10), None, None, None, "DE", False, date(2020, 9, 1), D(100)).kosten == D("11.60")
    # Land ohne Satz: Satz des Unternehmens; privat: ohne USt.
    assert kosten.berechnen(k, D(10), None, None, None, "XX", False, tag, D(0)).kosten == D(12)
    assert kosten.berechnen(k, D(10), None, None, None, "AT", True, tag, D(0)).kosten == D(10)


def test_beim_speichern_und_auswertung(db, daten):
    namen = ("voll", "zweites", "ausland", "ohne")
    assert [daten[f"v_{n}"].kosten for n in namen] == [D(10), D(10), D("11.90"), D(10)]
    a = auswerten(db, zeitraum("monat", 2026, 9), app_einstellungen.laden(db))
    assert a.gesamt.kosten == D("41.90") and a.gesamt.kosten_geschaetzt == D(0)  # geschätzte USt. voll abziehbar
    # Vorsteuerabzug des Unternehmens gilt für alle Posten, mit und ohne Fahrzeug (ADR 0025)
    abzug_setzen(db, "50")
    assert [daten[f"v_{n}"].kosten for n in namen] == [D(11), D(11), D("11.90"), D(11)]
    a = auswerten(db, zeitraum("monat", 2026, 9), app_einstellungen.laden(db))
    assert a.gesamt.kosten == D("44.90") and a.gesamt.kosten_geschaetzt == D(3)  # je 1 geschätzte USt.
    assert a.fahrzeug(daten["zweites"].id).summe.kosten == D(11)


def test_fahrzeug_ohne_vorsteuerfeld(angemeldet, daten):
    seite = angemeldet.get(f"/stammdaten/fahrzeuge/{daten['voll'].id}").text
    assert "vorsteuer" not in seite.lower()


def test_einstellungen_und_steuersaetze(angemeldet, db, daten):
    basis = {"stichtag": "ende", "topliste_m": "", "topliste_mindestmenge": "20", "strompreis_vorbelegung": "0,30"}
    seite = angemeldet.get("/einstellungen").text
    assert 'id="kosten"' in seite and "Österreich <small>(AT)</small>" in seite and '<option value="AT" selected>' in seite
    assert 'name="vorsteuer_prozent"' in seite and "Kleinunternehmer" in seite
    # Vorsteuerabzug 0 % → alle Vorgänge (mit und ohne Fahrzeug) tragen die geschätzte USt.
    assert angemeldet.post("/einstellungen", data=basis | {"vorsteuer_prozent": "150"}).status_code == 422
    angemeldet.post("/einstellungen", data=basis | {"vorsteuer_prozent": "0"})
    for n in ("voll", "ohne"):
        db.refresh(daten[f"v_{n}"])
    assert app_einstellungen.laden(db).vorsteuer_prozent == D(0)
    assert daten["v_voll"].kosten == daten["v_ohne"].kosten == D(12)
    # Land des Unternehmens DE: österreichische USt. wird ausländisch (voll), deutsche abziehbar
    angemeldet.post("/einstellungen", data=basis | {"vorsteuer_prozent": "100", "firmenland": "DE"})
    for n in ("voll", "ausland"):
        db.refresh(daten[f"v_{n}"])
    assert daten["v_voll"].kosten == D(12) and daten["v_ausland"].kosten == D(10)
    angemeldet.post("/einstellungen", data=basis | {"firmenland": "AT", "vorsteuer_prozent": "0"})
    # Steuersatz AT ab 1.9.2026 auf 10 %: geschätzte USt. sinkt
    angemeldet.post("/einstellungen/steuersatz", data={"land": "AT", "gueltig_ab": "2026-09-01", "satz": "10"})
    db.refresh(daten["v_zweites"])
    assert daten["v_zweites"].kosten == D(11)
    neu = db.scalar(select(Steuersatz).where(Steuersatz.land == "AT", Steuersatz.gueltig_ab == date(2026, 9, 1)))
    angemeldet.post(f"/einstellungen/steuersatz/{neu.id}/loeschen")
    db.refresh(daten["v_zweites"])
    assert daten["v_zweites"].kosten == D(12)
    antwort = angemeldet.post("/einstellungen/steuersatz", data={"land": "AT", "gueltig_ab": "x", "satz": "10"})
    assert "nicht gespeichert" in antwort.text


def test_anzeige(angemeldet, db, daten):
    abzug_setzen(db, "0")
    detail = angemeldet.get(f"/ladevorgaenge/{daten['v_zweites'].id}").text
    assert "12,00 €" in detail and "netto 10,00 €" in detail and "USt. 2,00 € (20 % AT) geschätzt" in detail
    dashboard = angemeldet.get(f"/?{SEP}").text
    assert "enthält 6,00 € geschätzte USt." in dashboard and "48 €" in dashboard
    csv = angemeldet.get(f"/ladevorgaenge/export.csv?{SEP}").content.decode("utf-8-sig")
    assert "Kosten €;Netto €;USt. €;USt.-Satz %;USt.-Land;USt. geschätzt" in csv
    assert "12,00;10,00;2,00;20,00;AT;ja" in csv


def test_ust_nachtragen(angemeldet, db, daten, monkeypatch):
    """Altbestand: USt. aus der Originaldatei des Imports (erneut geparst) – zugeordnet über die externe ID (sonst
    Beginn, Ende und Netto);
    vorhandene Angaben bleiben, danach Kosten neu berechnet."""
    from app.parsers import PARSER
    from app.parsers.basis import Ergebnis, Rechnung, Vorgang
    from app.services import importe, ust_nachtrag
    abzug_setzen(db, "0")
    v = daten["v_zweites"]
    imp = db.get(Import, v.import_id)
    imp.parser_key = "linz_ag"
    v.externe_id = "T-1"  # alle Testvorgänge haben dieselbe Zeit und denselben Betrag
    db.flush()
    quelle = Vorgang(None, None, v.start, v.ende, v.kwh, kosten_netto=v.kosten_netto, externe_id="T-1",
                     ust_betrag=D("1.00"), ust_satz=D(10), ust_land="AT")
    monkeypatch.setattr(type(PARSER["linz_ag"]), "parsen_datei",
                        lambda self, pfad, name=None: Ergebnis(rechnung=Rechnung(), vorgaenge=[quelle]))
    monkeypatch.setattr(importe, "datei", lambda i: type("P", (), {"exists": lambda self: True})())
    antwort = angemeldet.post("/einstellungen/ust-nachtragen")
    assert "USt. nachgetragen: 1 Ladevorgang" in antwort.text
    db.refresh(v)
    assert (v.ust_betrag, v.ust_satz, v.kosten) == (D("1.00"), D(10), D(11))  # 0 % Vorsteuerabzug
    assert db.get(Ladevorgang, daten["v_ausland"].id).ust_land == "DE"  # vorhandene USt. unverändert
    assert "zuletzt am" in angemeldet.get("/einstellungen").text


def test_geschaetzte_ust_gekennzeichnet(angemeldet, db, daten):
    """≈ an Liste, Summe und Kennzahlen, sobald geschätzte USt. in den Kosten steckt; SQL und Python sind sich einig."""
    alle = db.scalars(select(Ladevorgang)).all()
    in_sql = set(db.scalars(select(Ladevorgang.id).where(kosten.ist_geschaetzt())))
    k = kosten.kontext(db)
    assert in_sql == {v.id for v in alle if v.kosten_geschaetzt}
    assert in_sql == {v.id for v in alle if kosten.fuer_vorgang(k, v).geschaetzt_in_kosten}
    seite = angemeldet.get(f"/ladevorgaenge?{SEP}").text
    assert ('title="enthält geschätzte USt."' in seite) is bool(in_sql)
