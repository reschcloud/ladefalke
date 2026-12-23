# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Vollständigkeit der Daten je Monat (Dashboard)."""
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import (Fahrer, Fahrzeug, Gebuehr, Import, ImportStatus, KennungTyp, Ladeart, Ladekarte, Ladevorgang,
                        Msp, ZuordnungFahrerFahrzeug, ZuordnungKarte, ZuordnungQuelle)
from app.services import app_einstellungen
from app.services.auswertung import zeitraum
from app.services.vollstaendigkeit import pruefen

D = Decimal
HEUTE = date(2026, 11, 5)


@pytest.fixture
def daten(db):
    """DCS (je Karte): K1 und K2 ab August, K3 erst ab Oktober; im September nur K1 mit Vorgang, K2 mit Gebühr.
    Wien Energie: Eintrag nur im August. Fahrzeug A (Anna) lädt im September über K1, Fahrzeug B (Bernd) nicht."""
    dcs = db.scalar(select(Msp).where(Msp.parser_key == "dcs"))
    we = db.scalar(select(Msp).where(Msp.parser_key == "wien_energie"))
    imp = Import(dateiname="v.pdf", datei_pfad="v.pdf", datei_hash="v" * 64, msp_id=dcs.id, ladeart=Ladeart.oeffentlich,
                 status=ImportStatus.abgeschlossen)
    imp_we = Import(dateiname="w.pdf", datei_pfad="w.pdf", datei_hash="w" * 64, msp_id=we.id,
                    ladeart=Ladeart.oeffentlich, status=ImportStatus.abgeschlossen,
                    abrechnungszeitraum_von=date(2026, 8, 1), abrechnungszeitraum_bis=date(2026, 8, 31))
    k1, k2, k3 = (Ladekarte(msp_id=dcs.id, kennung=f"VK{i}", kennung_typ=KennungTyp.kartennummer) for i in (1, 2, 3))
    kw = Ladekarte(msp_id=we.id, kennung="VKW", kennung_typ=KennungTyp.kartennummer)
    a, b = Fahrzeug(kennzeichen="V-A 1"), Fahrzeug(kennzeichen="V-B 1")
    anna, bernd = Fahrer(name="Anna V"), Fahrer(name="Bernd V")
    db.add_all([imp, imp_we, k1, k2, k3, kw, a, b, anna, bernd])
    db.flush()
    db.add_all([ZuordnungFahrerFahrzeug(fahrer_id=anna.id, fahrzeug_id=a.id, gueltig_ab=date(2026, 1, 1)),
                ZuordnungFahrerFahrzeug(fahrer_id=bernd.id, fahrzeug_id=b.id, gueltig_ab=date(2026, 1, 1)),
                ZuordnungKarte(ladekarte_id=k1.id, fahrer_id=anna.id, gueltig_ab=date(2026, 1, 1))])
    db.add_all([ZuordnungKarte(ladekarte_id=k.id, fahrzeug_id=a.id, gueltig_ab=date(2026, 1, 1)) for k in (k2, k3, kw)])

    def lv(karte, monat, fz=None, msp=dcs, i=imp):
        db.add(Ladevorgang(import_id=i.id, msp_id=msp.id, ladekarte_id=karte.id, start=datetime(2026, monat, 10, 8),
                           ende=datetime(2026, monat, 10, 9), kwh=D(10), kosten_netto=D(5),
                           ladeart=Ladeart.oeffentlich, fahrzeug_id=fz.id if fz else None,
                           zuordnung_quelle=ZuordnungQuelle.automatisch if fz else ZuordnungQuelle.keine))

    lv(k1, 8, a)
    lv(k2, 8, a)
    lv(k1, 9, a)
    lv(k3, 10, a)
    lv(k1, 10)  # ohne Fahrzeug
    db.add(Gebuehr(import_id=imp.id, ladekarte_id=k2.id, bezeichnung="Grundgebühr", betrag_netto=D(1),
                   zeitraum_von=date(2026, 9, 1)))
    lv(kw, 8, None, we, imp_we)
    db.flush()
    return {"kw": kw, "k1": k1, "k2": k2, "k3": k3, "we": we, "dcs": dcs, "a": a, "b": b, "anna": anna, "bernd": bernd}


def _pruefen(db, z):
    return pruefen(db, z, app_einstellungen.laden(db), heute=HEUTE)


def test_monat_mit_luecken_und_hinweisen(db, daten):
    st = _pruefen(db, zeitraum("monat", 2026, 9)).monate[0]
    assert st.status == "fehlt"
    luecken = {l.msp.name: l for l in st.luecken}
    assert set(luecken) == {daten["we"].name}  # DCS: K1 Vorgang, K2 Gebühr, K3 erst ab Oktober erwartet
    assert luecken[daten["we"].name].karten == []
    assert st.fahrzeuge_ohne == [daten["b"]] and st.fahrer_ohne == [daten["bernd"]]  # Anna lädt über K1


def test_je_karte(db, daten):
    st = _pruefen(db, zeitraum("monat", 2026, 10)).monate[0]
    dcs = next(l for l in st.luecken if l.msp.id == daten["dcs"].id)
    assert dcs.karten == [daten["k2"]] and dcs.karten_erwartet == 3  # K1 und K3 haben Vorgänge
    assert st.ohne_fahrzeug == 1


def _zuordnung_bis(db, karte, bis):
    z = db.scalar(select(ZuordnungKarte).where(ZuordnungKarte.ladekarte_id == karte.id))
    z.gueltig_bis = bis
    db.flush()


def test_karte_ohne_zuordnung_im_monat_nicht_erwartet(db, daten):
    """K2 ist ab Oktober niemandem mehr zugeordnet (z. B. BMW-Karte in der Schublade) – keine Lücke."""
    _zuordnung_bis(db, daten["k2"], date(2026, 9, 30))
    st = _pruefen(db, zeitraum("monat", 2026, 10)).monate[0]
    assert not any(l.msp.id == daten["dcs"].id for l in st.luecken)


def test_karte_nur_teilweise_zugeordnet_wird_erwartet(db, daten):
    _zuordnung_bis(db, daten["k2"], date(2026, 10, 3))
    st = _pruefen(db, zeitraum("monat", 2026, 10)).monate[0]
    dcs = next(l for l in st.luecken if l.msp.id == daten["dcs"].id)
    assert dcs.karten == [daten["k2"]] and dcs.karten_erwartet == 3


def test_msp_ohne_zugeordnete_karte_im_monat_nicht_erwartet(db, daten):
    _zuordnung_bis(db, daten["kw"], date(2026, 8, 31))
    st = _pruefen(db, zeitraum("monat", 2026, 9)).monate[0]
    assert st.status == "ok" and not st.luecken


def test_laufender_monat_offen_und_zukunft_fehlt(db, daten):
    v = _pruefen(db, zeitraum("quartal", 2026, 4))  # Okt, Nov (laufend); Dez liegt in der Zukunft
    assert [m.label for m in v.monate] == ["10/2026", "11/2026"]
    assert v.monate[1].status == "offen" and not v.monate[1].luecken
    assert v.status == "fehlt" and len(v.unvollstaendig) == 1
    assert _pruefen(db, zeitraum("monat", 2026, 11)).status == "offen"
    assert _pruefen(db, zeitraum("monat", 2027, 1)).monate == []


def test_prozent_erwarteter_eintraege(db, daten):
    """Prozent = vorhandene ÷ erwartete Einträge (je MSP bzw. je Karte), abgerundet; Hinweise zählen nicht."""
    q3 = _pruefen(db, zeitraum("quartal", 2026, 3))
    assert [(m.erwartet, m.fehlend) for m in q3.monate] == [(0, 0), (3, 0), (3, 1)]  # Juli: noch nichts erwartet
    assert (q3.erwartet, q3.vorhanden, q3.prozent) == (6, 5, 83)
    assert q3.hinweise > 0  # Fahrzeug B ohne Ladung – ändert die Prozent nicht
    okt = _pruefen(db, zeitraum("monat", 2026, 10))
    assert (okt.erwartet, okt.vorhanden, okt.prozent) == (4, 2, 50)
    assert _pruefen(db, zeitraum("monat", 2026, 11)).prozent is None  # laufender Monat zählt nicht


def test_vor_dem_ersten_eintrag_nichts_erwartet(db, daten):
    assert _pruefen(db, zeitraum("monat", 2026, 7)).monate[0].luecken == []


def test_dashboard_zeigt_vollstaendigkeit(angemeldet, db, daten):
    text = angemeldet.get("/?art=monat&jahr=2026&nr=10").text
    assert "Daten zu 50 % vollständig" in text and "1 von 3 Karten ohne Eintrag" in text  # 2 von 4 erwartet
    assert f'href="/stammdaten/ladekarten/{daten["k2"].id}"' in text and "V-A 1" in text
    text = angemeldet.get("/?art=quartal&jahr=2026&nr=3").text
    assert "Daten zu 83 % vollständig – Lücken in 1 von 3 Monaten" in text  # Sept. fehlt Wien Energie: 5 von 6
    assert "5 von 6 erwarteten Einträgen vorhanden" in text


def test_schnitt_nur_vollstaendige_monate(db, daten):
    """Ø pro Monat (und Auto) zählt nur Monate, die laut Vollständigkeitsprüfung vollständig sind (ADR 0028):
    Fahrzeug A lädt im August (vollständig), September und Oktober (Wien Energie fehlt) – nur August zählt, auch die
    Gebühr im September nicht."""
    from app.services.auswertung import auswerten
    einst, aug = app_einstellungen.laden(db), date(2026, 8, 1)
    a = auswerten(db, zeitraum("quartal", 2026, 3), einst)
    assert aug in a.vollstaendige_monate and date(2026, 9, 1) not in a.vollstaendige_monate
    za = a.fahrzeug(daten["a"].id)
    assert za.summe.anzahl == 3 and za.summe.gebuehren == D(1)
    s = a.schnitt_je_auto
    assert (s.anzahl, s.kosten, s.kwh) == (2, za.je_monat[aug].kosten, D(20))
    assert s.titel == "Ø über 1.0 Monate mit Ladungen und vollständigen Daten"
    assert a.schnitt(za).kosten == s.kosten
    anna = a.fahrer_zeile(daten["anna"].id)
    assert a.schnitt(anna).anzahl == anna.je_monat[aug].anzahl < anna.summe.anzahl
    # nur unvollständige Monate: kein Schnitt
    assert auswerten(db, zeitraum("monat", 2026, 10), einst).schnitt_je_auto is None
    # ohne Prüfung (Vergleichszeiträume) zählen alle Monate mit Ladungen
    assert auswerten(db, zeitraum("quartal", 2026, 3), einst, mit_vollstaendigkeit=False).vollstaendige_monate is None


def test_rechnungsdatum_ist_kein_abrechnungsmonat(db, daten):
    """Rechnung ohne Abrechnungszeitraum, Datum im Folgemonat: Der Folgemonat gilt dadurch nicht als vorhanden."""
    db.add(Import(dateiname="ohne.pdf", datei_pfad="ohne.pdf", datei_hash="o" * 64, msp_id=daten["we"].id,
                  ladeart=Ladeart.oeffentlich, status=ImportStatus.abgeschlossen, rechnungsdatum=date(2026, 9, 3)))
    db.flush()
    [september] = _pruefen(db, zeitraum("monat", 2026, 9)).monate
    assert september.fehlend == 1  # Wien Energie fehlt weiterhin (DCS ist vollständig)
