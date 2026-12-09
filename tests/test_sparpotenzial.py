# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Sparpotenzial als Maßnahmen (ADR 0029): Karte wählen, ausgeben, umhängen, zuweisen, kündigen – Verfügbarkeit am
Ladetag, keine Doppelzählung; Web-Ansicht, CPO-Detailseite, Export und PDF-Report. Alle Werte erfunden."""
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.models import (Fahrer, Fahrzeug, Gebuehr, Import, ImportStatus, KennungTyp, Ladeart, Ladekarte, Ladevorgang,
                        Msp, ZuordnungFahrerFahrzeug, ZuordnungKarte, ZuordnungQuelle)
from app.services import app_einstellungen, sparpotenzial
from app.services.auswertung import auswerten, zeitraum

SEP = "art=monat&jahr=2026&nr=9"
CPO = "AT*SPA"


class Daten:
    """Kleiner Baukasten: drei MSP, Personen, Karten, Ladungen und Gebühren im September 2026."""

    def __init__(self, db):
        self.db = db
        self.msp = {k: db.scalar(select(Msp).where(Msp.parser_key == k)) for k in ("dcs", "wien_energie", "linz_ag")}
        self.imp = {k: Import(dateiname=f"{k}.pdf", datei_pfad=f"{k}.pdf", datei_hash=k[0] * 64, msp_id=m.id,
                              ladeart=Ladeart.oeffentlich, status=ImportStatus.abgeschlossen)
                    for k, m in self.msp.items()}
        db.add_all(self.imp.values())
        db.flush()
        self.tag = iter(range(1, 29))

    def person(self, name):
        f = Fahrer(name=name)
        self.db.add(f)
        self.db.flush()
        return f

    def karte(self, kennung, msp, fahrer=None, fahrzeug=None, ab=date(2026, 1, 1), bis=None):
        k = Ladekarte(msp=self.msp[msp], kennung=kennung, kennung_typ=KennungTyp.kartennummer)
        self.db.add(k)
        self.db.flush()
        if fahrer or fahrzeug:
            self.db.add(ZuordnungKarte(ladekarte_id=k.id, fahrer_id=fahrer.id if fahrer else None,
                                       fahrzeug_id=fahrzeug.id if fahrzeug else None, gueltig_ab=ab, gueltig_bis=bis))
        return k

    def laden(self, karte, kwh, kosten, stromart="AC", tag=None, cpo=CPO, ladeart=Ladeart.oeffentlich, fahrzeug=None):
        t = tag or next(self.tag)
        m = next(k for k, v in self.msp.items() if v.id == karte.msp_id)
        self.db.add(Ladevorgang(import_id=self.imp[m].id, msp_id=karte.msp_id, ladekarte_id=karte.id,
                                fahrzeug_id=fahrzeug.id if fahrzeug else None,
                                start=datetime(2026, 9, t, 8), ende=datetime(2026, 9, t, 9), kwh=D(kwh),
                                kosten_netto=D(kosten), betreiber_id=cpo, stromart=stromart, ladeart=ladeart,
                                zuordnung_quelle=ZuordnungQuelle.keine))

    def gebuehr(self, karte, betrag, monat=9):
        m = next(k for k, v in self.msp.items() if v.id == karte.msp_id)
        self.db.add(Gebuehr(import_id=self.imp[m].id, ladekarte_id=karte.id, bezeichnung="Grundgebühr",
                            betrag_netto=D(betrag), zeitraum_von=date(2026, monat, 1), zeitraum_bis=date(2026, monat, 28)))

    def rechnen(self):
        self.db.flush()
        a = auswerten(self.db, zeitraum("monat", 2026, 9), app_einstellungen.laden(self.db))
        return a, sparpotenzial.berechnen(self.db, a)


@pytest.fixture
def x(db):
    return Daten(db)


@pytest.fixture
def grund(x):
    """Anna lädt mit DCS (0,70 €/kWh AC), Bernd mit Wien Energie (0,40 → günstigster), Cora mit LINZ AG (0,20, aber
    unter 20 kWh → kein Vergleich); Annas DC-Ladung hat keinen anderen MSP."""
    anna, bernd, cora = x.person("Anna Spar"), x.person("Bernd Spar"), x.person("Cora Spar")
    k = {"anna": x.karte("SPAR-anna", "dcs", anna), "bernd": x.karte("SPAR-bernd", "wien_energie", bernd),
         "cora": x.karte("SPAR-cora", "linz_ag", cora)}
    x.laden(k["anna"], "30", "21.00")
    x.laden(k["bernd"], "25", "10.00")
    x.laden(k["cora"], "5", "1.00")
    x.laden(k["anna"], "40", "32.00", "DC")
    return {"anna": anna, "bernd": bernd, "cora": cora, "karten": k}


def test_fehlende_karte_wird_neu_ausgegeben(x, grund):
    a, sp = x.rechnen()
    anna = grund["anna"]
    zeile = sp.cpo_zeile(CPO, anna.id, grund["karten"]["anna"])
    assert (zeile.wahl, zeile.fehlt) == (D(0), D("9.00"))  # 21 − 30 × 0,40; DC ohne Vergleich
    assert "fehlende Karte Wien Energie 0,40 €/kWh → 9,00 €" in zeile.tooltip
    [m] = sp.massnahmen  # Bernds Karte umhängen geht nicht: er hätte dann keine verwendbare Karte
    assert (m.art, m.fahrer, m.msp_ziel, m.gewinn, m.gebuehr, m.netto) == ("neu", anna, "Wien Energie", D("9.00"),
                                                                          None, D("9.00"))
    assert [(t.cpo, t.stromart, t.kwh, t.preis_ziel) for t in m.teile] == [(CPO, "AC", D(30), D("0.40"))]
    assert ("fahrer", str(anna.id)) in m.filter and ("betreiber", CPO) in m.filter
    assert sp.gesamt == sp.karten == D("9.00") and sp.wahl == 0 and sp.pro_jahr(sp.gesamt) == D("108.00")
    assert sp.grundgebuehren["Wien Energie"] is None


def test_eigene_karte_nur_wenn_am_ladetag_verfuegbar(x, grund):
    """Anna hat eine Wien-Energie-Karte erst ab 10.09.: die Ladung davor zählt als „fehlt“, die danach als Kartenwahl."""
    anna = grund["anna"]
    x.karte("SPAR-anna-we", "wien_energie", anna, ab=date(2026, 9, 10))
    x.laden(grund["karten"]["anna"], "10", "7.00", tag=20)  # nach dem 10.: 7 − 10 × 0,40 = 3
    _, sp = x.rechnen()
    zeile = sp.cpo_zeile(CPO, anna.id, grund["karten"]["anna"])
    assert (zeile.wahl, zeile.fehlt) == (D("3.00"), D("9.00"))
    wahl = next(m for m in sp.massnahmen if m.art == "wahl")
    assert (wahl.msp_bisher, wahl.msp_ziel, wahl.netto) == ("DCS / BMW Charging", "Wien Energie", D("3.00"))
    # Die Karte hat Anna inzwischen: „Karte ausgeben“ ist erledigt und keine Maßnahme mehr
    assert [m.art for m in sp.massnahmen] == ["wahl"] and sp.gesamt == D("3.00")
    [regel] = sp.regeln
    assert (regel.cpo, regel.msp_ziel, regel.gewinn, list(regel.wer)) == (CPO, "Wien Energie", D("3.00"), ["Anna Spar"])


def test_karte_fuer_kartenwahl_bleibt(x, grund):
    """Annas Wien-Energie-Karte soll sie selbst nutzen (Kartenwahl) – Cora bekommt sie deshalb nicht umgehängt."""
    anna = grund["anna"]
    annas_we = x.karte("SPAR-anna-we", "wien_energie", anna)
    x.laden(grund["karten"]["cora"], "20", "11.00")  # Cora: 0,48 €/kWh – mit Wien Energie 2 € billiger
    _, sp = x.rechnen()
    assert not any(m.karte == annas_we for m in sp.massnahmen)
    assert ("Cora Spar", "neu") in [(m.wer, m.art) for m in sp.massnahmen]


def test_umhaengen_schlaegt_neue_karte_mit_grundgebuehr(x, grund):
    """Dora hat eine Wien-Energie-Karte, braucht sie aber nicht; eine neue Karte kostet 5 € im Monat."""
    dora = x.person("Dora Spar")
    doras = x.karte("SPAR-dora", "wien_energie", dora)
    x.gebuehr(doras, "5.00")
    x.gebuehr(grund["karten"]["bernd"], "5.00")
    _, sp = x.rechnen()
    assert sp.grundgebuehren["Wien Energie"] == D("5.00")
    [m] = sp.massnahmen
    assert (m.art, m.karte, m.inhaber, m.gewinn, m.verlust, m.netto) == ("umhaengen", doras, "Dora Spar",
                                                                         D("9.00"), D(0), D("9.00"))
    assert "Grundgebühr 5,00 €, netto 4,00 €" in m.alternative
    assert sp.anzahl("kuendigen") == 0  # Doras Karte ist umgehängt, Bernd braucht seine


def test_neue_karte_mit_grundgebuehr_und_freie_karte(x, grund):
    x.gebuehr(grund["karten"]["bernd"], "5.00")
    _, sp = x.rechnen()
    [m] = sp.massnahmen
    assert (m.art, m.gebuehr, m.netto) == ("neu", D("5.00"), D("4.00"))
    frei = x.karte("SPAR-frei", "wien_energie")  # aktiv, niemandem zugeordnet
    _, sp = x.rechnen()
    [m] = sp.massnahmen
    assert (m.art, m.karte, m.inhaber, m.netto) == ("zuweisen", frei, None, D("9.00"))


def test_keine_doppelzaehlung(x, grund):
    """LINZ AG wird mit Coras zusätzlichen kWh zum Vergleich (0,48): allein brächte sie Anna 6,60 €, nach Wien Energie
    (9 €) aber nichts mehr. Cora selbst spart mit Wien Energie 12 − 25 × 0,40 = 2 €."""
    x.laden(grund["karten"]["cora"], "20", "11.00")  # Cora: 25 kWh, 12 € → 0,48 €/kWh
    _, sp = x.rechnen()
    assert [(m.wer, m.art, m.msp_ziel, m.netto) for m in sp.massnahmen] == [
        ("Anna Spar", "neu", "Wien Energie", D("9.00")), ("Cora Spar", "neu", "Wien Energie", D("2.00"))]
    assert sp.cpo_zeile(CPO, grund["anna"].id, grund["karten"]["anna"]).fehlt == D("9.00")


def test_kuendigen(x, grund):
    emil = x.person("Emil Spar")
    emils = x.karte("SPAR-emil", "linz_ag", emil)
    x.gebuehr(emils, "3.00")
    privat = x.karte("SPAR-wallbox", "linz_ag", emil)  # mit privaten Ladungen: nie kündigen
    x.gebuehr(privat, "3.00")
    x.laden(privat, "10", "2.00", ladeart=Ladeart.privat)
    _, sp = x.rechnen()
    k = next(m for m in sp.massnahmen if m.art == "kuendigen")
    assert (k.karte, k.wer, k.gebuehr, k.verlust, k.netto) == (emils, "Emil Spar", D("3.00"), D(0), D("3.00"))
    assert sp.anzahl("kuendigen") == 1 and sp.kuendigen == D("3.00")


def test_pool_nur_kartenwahl(x, db, grund):
    """Poolfahrzeug mit zwei Fahrer:innen und zwei Fahrzeugkarten: Kartenwahl zählt, Karten ausgeben nicht."""
    fz = Fahrzeug(kennzeichen="W-POOL1")
    db.add(fz)
    db.flush()
    for f in (grund["bernd"], grund["cora"]):
        db.add(ZuordnungFahrerFahrzeug(fahrer_id=f.id, fahrzeug_id=fz.id, gueltig_ab=date(2026, 1, 1)))
    dcs = x.karte("SPAR-pool-dcs", "dcs", fahrzeug=fz)
    x.karte("SPAR-pool-we", "wien_energie", fahrzeug=fz)
    x.laden(dcs, "20", "16.00", fahrzeug=fz)  # 0,80; Wien Energie im Fahrzeug: 20 × 0,40 = 8 → 8 €
    _, sp = x.rechnen()
    pool = next(m for m in sp.massnahmen if m.art == "wahl")
    assert (pool.wer, pool.fahrer, pool.netto) == ("Poolfahrzeug W-POOL1", None, D("8.00"))
    assert ("fahrzeug_id", str(fz.id)) in pool.filter
    assert not any(m.art in ("neu", "umhaengen", "zuweisen") and m.fahrer is None for m in sp.massnahmen)


def test_web_ansicht_und_export(angemeldet, x, grund):
    x.rechnen()
    seite = angemeldet.get(f"/sparpotenzial?{SEP}").text
    assert 'href="/sparpotenzial" aria-current="page">Sparpotenzial' in seite  # eigener Menüpunkt
    assert "Sparpotenzial" in seite and "Karte ausgeben" in seite and "Anna Spar" in seite and "9,00 €" in seite
    assert "Kurzer Zeitraum" in seite and "ohne Grundgebühr" in seite
    regeln = angemeldet.get(f"/sparpotenzial?{SEP}&ansicht=regeln").text
    assert "Regeln für alle" in regeln and "niemand eine teurere Karte" in regeln
    csv = angemeldet.get(f"/sparpotenzial/export/massnahmen.csv?{SEP}").content.decode("utf-8-sig")
    assert "Maßnahme" in csv.splitlines()[0] and "Karte ausgeben;Anna Spar" in csv
    cpo = angemeldet.get(f"/auswertungen/cpo/{CPO}?{SEP}").text
    assert "Sparpot. Karte fehlt" in cpo and "fehlende Karte Wien Energie 0,40 €/kWh → 9,00 €" in cpo
    assert "wenig Daten" in cpo and 'class="marker">günstigster' in cpo
    csv = angemeldet.get(f"/auswertungen/export/cpo_personen.csv?{SEP}&cpo={CPO}").content.decode("utf-8-sig")
    assert "Sparpotenzial fehlende Karte €" in csv.splitlines()[0] and "SPAR-anna" in csv and "9,00" in csv


def test_pdf_report(angemeldet, x, grund):
    x.rechnen()
    assert "Karten und Preise je" in angemeldet.get(f"/reports?{SEP}").text
    antwort = angemeldet.get(f"/reports/karten-cpo.pdf?{SEP}")
    assert antwort.status_code == 200 and antwort.content.startswith(b"%PDF")
    assert "ladefalke-karten-cpo-09-2026.pdf" in antwort.headers["content-disposition"]
    import pypdfium2
    text = "".join(seite.get_textpage().get_text_range() for seite in pypdfium2.PdfDocument(antwort.content))
    assert "Sparmaßnahmen" in text and "Anna Spar" in text and "9,00 €" in text and "Wien Energie" in text


def test_report_sparmassnahmen(angemeldet, x, grund):
    """Top 10 als eigener Report: Download, Abschnitt auf der Reports-Seite."""
    for i in range(12):  # zwölf Personen mit fehlender Karte → zwölf Maßnahmen, im Report nur zehn
        p = x.person(f"Person {i:02d}")
        x.laden(x.karte(f"SPAR-p{i}", "dcs", p), "10", f"{6 + i}.00", tag=(i % 27) + 1)
    x.rechnen()
    seite = angemeldet.get(f"/reports?{SEP}").text
    assert 'id="sparmassnahmen"' in seite and "/reports/sparmassnahmen.pdf?" in seite
    antwort = angemeldet.get(f"/reports/sparmassnahmen.pdf?{SEP}")
    assert antwort.status_code == 200 and "ladefalke-sparmassnahmen-09-2026.pdf" in antwort.headers["content-disposition"]
    import pypdfium2
    text = "".join(s.get_textpage().get_text_range() for s in pypdfium2.PdfDocument(antwort.content))
    assert "Die 10 größten Maßnahmen" in text and "Person 11" in text and "Weitere 3 Maßnahmen" in text
