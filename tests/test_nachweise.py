# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Nachweise: Führerscheinkontrollen und Kenntnisnahmen der Fuhrparkrichtlinie (Fassungen, Zurücksetzen, Fristen,
Report)."""
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import einstellungen, heute
from app.models import Aenderung, Fahrer, Fuehrerscheinkontrolle, RichtlinieFassung, RichtlinieKenntnisnahme, RichtlinieReset
from app.services import app_einstellungen, fristen, nachweise
from app.services.fristen import NIE, naechste_kenntnisnahme
from app.services.fristen_mail import zeile

PDF = b"%PDF-1.4\n% Testfassung\n"


@pytest.fixture
def ablage(tmp_path, monkeypatch):
    monkeypatch.setattr(einstellungen(), "upload_dir", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


def _person(db, name: str, **felder) -> Fahrer:
    f = Fahrer(name=name, **felder)
    db.add(f)
    db.flush()
    return f


def _hochladen(client, bezeichnung: str, zuruecksetzen: str | None, gueltig_ab=None, inhalt: bytes = PDF):
    daten = {"bezeichnung": bezeichnung, "gueltig_ab": (gueltig_ab or heute()).isoformat()}
    if zuruecksetzen is not None:
        daten["zuruecksetzen"] = zuruecksetzen
    return client.post("/einstellungen/richtlinie", data=daten,
                       files={"datei": (f"{bezeichnung}.pdf", inhalt, "application/pdf")})


def test_kontrollen_als_eintraege(angemeldet, db):
    app_einstellungen.speichern(db, {"feature_fuehrerschein": "1"})
    f = _person(db, "Nachweis Nora")
    tag = heute()
    antwort = angemeldet.post(f"/stammdaten/fahrer/{f.id}/nachweis/kontrolle",
                              data={"datum": (tag - timedelta(days=3)).isoformat(), "notiz": "Original vorgelegt"})
    assert antwort.status_code == 200 and "Führerscheinkontrolle vom" in antwort.text
    angemeldet.post(f"/stammdaten/fahrer/{f.id}/nachweis/kontrolle", data={"datum": (tag - timedelta(days=200)).isoformat()})
    db.refresh(f)
    assert f.fuehrerschein_kontrolle == tag - timedelta(days=3)  # die letzte zählt, nicht die zuletzt erfasste
    eintraege = nachweise.kontrollen(db, f.id)
    assert [k.datum for k in eintraege] == [tag - timedelta(days=3), tag - timedelta(days=200)]
    assert eintraege[0].notiz == "Original vorgelegt" and eintraege[0].erfasst_von == "admin"
    seite = angemeldet.get(f"/stammdaten/fahrer/{f.id}").text
    assert 'id="nachweise"' in seite and "Original vorgelegt" in seite and "Kontrolle eintragen" in seite
    assert 'name="fuehrerschein_kontrolle"' not in seite  # kein Datumsfeld mehr im Stammdatenformular
    # Protokoll: jeder Eintrag einzeln
    assert db.scalar(select(Aenderung).where(Aenderung.objekt_typ == "fuehrerscheinkontrolle",
                                             Aenderung.bezeichnung.contains("Nachweis Nora")))
    # Entfernen (nur Admin): letzte Kontrolle wird neu bestimmt
    angemeldet.post(f"/stammdaten/fahrer/{f.id}/nachweis/kontrolle/{eintraege[0].id}/loeschen")
    db.refresh(f)
    assert f.fuehrerschein_kontrolle == tag - timedelta(days=200)
    # Mit Nachweisen wird die Person nicht gelöscht, sondern deaktiviert
    angemeldet.post(f"/stammdaten/fahrer/{f.id}/loeschen")
    db.refresh(f)
    assert db.get(Fahrer, f.id) is not None and not f.aktiv


def test_nachweise_nur_mit_feature(angemeldet, db):
    f = _person(db, "Ohne Feature")
    assert angemeldet.post(f"/stammdaten/fahrer/{f.id}/nachweis/kontrolle",
                           data={"datum": heute().isoformat()}).status_code == 404
    assert angemeldet.post(f"/stammdaten/fahrer/{f.id}/nachweis/kenntnisnahme",
                           data={"datum": heute().isoformat()}).status_code == 404
    assert 'id="nachweise"' not in angemeldet.get(f"/stammdaten/fahrer/{f.id}").text
    assert 'id="nachweise"' not in angemeldet.get("/reports").text


def test_fassungen_zuruecksetzen_und_fristen(angemeldet, db, ablage):
    app_einstellungen.speichern(db, {"feature_richtlinie": "1"})
    for alt in db.scalars(select(Fahrer)):  # vorhandene Testdaten nicht mitzählen
        alt.aktiv = False
    tag = heute()
    anna, berta, carla = _person(db, "Anna Akzeptiert"), _person(db, "Berta Nie"), _person(db, "Carla Früher")
    db.commit()  # Fehlerfälle unten rollen zurück (db.rollback) – die Testdaten sollen bleiben
    # Rückfrage ist Pflicht; nur PDF
    assert "Bitte beantworten" in _hochladen(angemeldet, "Fassung 1", None, tag - timedelta(days=90)).text
    assert "muss ein PDF" in _hochladen(angemeldet, "Fassung 1", "nein", inhalt=b"kein pdf").text
    assert not db.scalars(select(RichtlinieFassung)).all()
    assert "bisherige Kenntnisnahmen gelten weiter" in _hochladen(angemeldet, "Fassung 1", "nein", tag - timedelta(days=90)).text
    nachweise.kenntnisnahme_eintragen(db, anna, tag - timedelta(days=10))
    nachweise.kenntnisnahme_eintragen(db, carla, tag - timedelta(days=60))
    eins = db.scalar(select(RichtlinieFassung).where(RichtlinieFassung.bezeichnung == "Fassung 1"))
    assert nachweise.kenntnisnahmen(db, anna.id)[0].fassung == eins
    assert angemeldet.get(f"/einstellungen/richtlinie/{eins.id}/datei").content == PDF

    e = app_einstellungen.laden(db)
    gemeldet = {x.name: x for x in fristen.ermitteln(db, e, tag) if x.art == "richtlinie"}
    assert set(gemeldet) == {"Berta Nie"} and gemeldet["Berta Nie"].faellig is None  # nie bestätigt: fehlt

    # Neue Fassung mit Zurücksetzen: frühere Kenntnisnahmen zählen nicht mehr, Frist = heute + Hinweisfrist
    antwort = _hochladen(angemeldet, "Fassung 2", "ja")
    assert "2 aktive Fahrer:innen müssen die neue Fassung bestätigen" in antwort.text
    assert nachweise.letzter_reset(db) == tag
    gemeldet = {x.name: x for x in fristen.ermitteln(db, e, tag) if x.art == "richtlinie"}
    assert set(gemeldet) == {"Anna Akzeptiert", "Berta Nie", "Carla Früher"}
    assert gemeldet["Anna Akzeptiert"].faellig == tag + timedelta(days=30) and gemeldet["Anna Akzeptiert"].zustand == "bald"
    liste = angemeldet.get("/stammdaten/fahrer").text
    assert "Neue Fuhrparkrichtlinie bestätigen bis" in liste and "Fuhrparkrichtlinie nicht bestätigt" in liste
    aufgaben = angemeldet.get("/aufgaben").text
    abschnitt = aufgaben.split('id="frist-richtlinie"')[1].split("</section>")[0]
    assert "Berta Nie</a> <strong>fehlt</strong>" in abschnitt and "Anna Akzeptiert" in abschnitt
    assert "Fuhrparkrichtlinie Anna Akzeptiert: fällig am" in zeile(gemeldet["Anna Akzeptiert"])

    # Neue Kenntnisnahme über die Seite der Person → erledigt, gehört zur neuen Fassung
    seite = angemeldet.post(f"/stammdaten/fahrer/{anna.id}/nachweis/kenntnisnahme", data={"datum": tag.isoformat()}).text
    assert "(Fassung 2)" in seite
    db.refresh(anna)
    assert "Anna Akzeptiert" not in {x.name for x in fristen.ermitteln(db, e, tag) if x.art == "richtlinie"}
    assert naechste_kenntnisnahme(anna, e, tag) == fristen.plus_monate(tag, 6)
    # Intervall 0: gilt bis zur nächsten Fassung
    app_einstellungen.speichern(db, {"richtlinie_intervall_monate": "0"})
    assert naechste_kenntnisnahme(anna, app_einstellungen.laden(db), tag) == NIE

    # Von Hand zurücksetzen: Kenntnisnahmen ab dem Tag des Zurücksetzens zählen weiter
    angemeldet.post("/einstellungen/richtlinie/zuruecksetzen")
    assert len(db.scalars(select(RichtlinieReset)).all()) == 2
    assert "Anna Akzeptiert" not in {x.name for x in fristen.ermitteln(db, app_einstellungen.laden(db), tag)
                                     if x.art == "richtlinie"}

    # Fassung mit Kenntnisnahmen bleibt; ohne lässt sie sich entfernen
    angemeldet.post(f"/einstellungen/richtlinie/{eins.id}/loeschen")
    assert db.get(RichtlinieFassung, eins.id) is not None
    _hochladen(angemeldet, "Fassung 3", "nein")
    drei = db.scalar(select(RichtlinieFassung).where(RichtlinieFassung.bezeichnung == "Fassung 3"))
    angemeldet.post(f"/einstellungen/richtlinie/{drei.id}/loeschen")
    assert db.get(RichtlinieFassung, drei.id) is None
    assert (ablage / eins.datei_pfad).exists()  # gleicher Inhalt: Datei bleibt, solange eine Fassung sie nutzt
    einst = angemeldet.get("/einstellungen").text
    assert "Fassung 2" in einst and "Zuletzt zurückgesetzt am" in einst
    # ausgewählte, noch nicht hochgeladene Fassung: verfolgt (Rückfrage beim Verlassen) und mit Hinweis
    assert 'id="richtlinie-neu" enctype="multipart/form-data" hx-boost="false" data-verfolgen' in einst
    assert 'data-erst-speichern-hinweis="richtlinie-neu" hidden' in einst


def test_anlegen_mit_ersten_nachweisen(angemeldet, db, ablage):
    app_einstellungen.speichern(db, {"feature_fuehrerschein": "1", "feature_richtlinie": "1"})
    tag = (heute() - timedelta(days=5)).isoformat()
    angemeldet.post("/stammdaten/fahrer/neu", data={"name": "Neu Nachweis", "aktiv": "on",
                                                     "fuehrerschein_kontrolle": tag, "richtlinie_kenntnisnahme": tag})
    f = db.scalar(select(Fahrer).where(Fahrer.name == "Neu Nachweis"))
    assert f.fuehrerschein_kontrolle == f.richtlinie_kenntnisnahme == heute() - timedelta(days=5)
    assert db.scalar(select(Fuehrerscheinkontrolle).where(Fuehrerscheinkontrolle.fahrer_id == f.id)).notiz \
        == "beim Anlegen eingetragen"
    assert db.scalar(select(RichtlinieKenntnisnahme).where(RichtlinieKenntnisnahme.fahrer_id == f.id)).fassung is None


def test_report_und_export(angemeldet, db, ablage):
    app_einstellungen.speichern(db, {"feature_fuehrerschein": "1", "feature_richtlinie": "1"})
    f = _person(db, "Report Rita")
    _hochladen(angemeldet, "Fassung R", "nein", heute() - timedelta(days=40))
    nachweise.kontrolle_eintragen(db, f, heute() - timedelta(days=2), "Sichtprüfung")
    nachweise.kenntnisnahme_eintragen(db, f, heute() - timedelta(days=1))
    zeitraum = f"art=frei&von={(heute() - timedelta(days=30)).isoformat()}&bis={heute().isoformat()}"
    seite = angemeldet.get("/reports?" + zeitraum).text
    assert 'id="nachweise"' in seite and "/reports/nachweise.pdf?" in seite
    pdf = angemeldet.get("/reports/nachweise.pdf?" + zeitraum)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    csv = angemeldet.get("/reports/nachweise.csv?" + zeitraum).content.decode("utf-8-sig")
    assert "Report Rita;Führerscheinkontrolle;;Sichtprüfung;admin" in csv
    assert "Report Rita;Kenntnisnahme Fuhrparkrichtlinie;Fassung R;" in csv
    assert angemeldet.get("/reports/nachweise.xlsx?" + zeitraum).content[:2] == b"PK"
    assert angemeldet.get("/reports/nachweise.doc?" + zeitraum).status_code == 404


def test_nachweis_direkt_in_den_aufgaben(angemeldet, db, ablage):
    """„Jetzt kontrolliert“ bzw. „Kenntnis genommen“ bei der Frist: Nachweis mit heutigem Datum, Frist verschwindet."""
    app_einstellungen.speichern(db, {"feature_fuehrerschein": "1", "feature_richtlinie": "1"})
    f = _person(db, "Halte Hanna")
    seite = angemeldet.get("/aufgaben").text
    assert f'action="/aufgaben/nachweis/kontrolle/{f.id}"' in seite and "Jetzt kontrolliert" in seite
    assert f'action="/aufgaben/nachweis/kenntnisnahme/{f.id}"' in seite and 'data-halten="2"' in seite
    antwort = angemeldet.post(f"/aufgaben/nachweis/kontrolle/{f.id}")
    assert antwort.status_code == 200 and "Führerscheinkontrolle vom" in antwort.text
    angemeldet.post(f"/aufgaben/nachweis/kenntnisnahme/{f.id}")
    db.refresh(f)
    assert f.fuehrerschein_kontrolle == heute() and f.richtlinie_kenntnisnahme == heute()
    assert nachweise.kontrollen(db, f.id)[0].erfasst_von == "admin"
    seite = angemeldet.get("/aufgaben").text
    assert f"/aufgaben/nachweis/kontrolle/{f.id}" not in seite
    assert angemeldet.post(f"/aufgaben/nachweis/unbekannt/{f.id}").status_code == 404
    app_einstellungen.speichern(db, {"feature_fuehrerschein": "", "feature_richtlinie": ""})
    assert angemeldet.post(f"/aufgaben/nachweis/kontrolle/{f.id}").status_code == 404


def test_stand_zeigt_bestaetigte_fassung(angemeldet, db, ablage):
    """Eine später hochgeladene, rückdatierte Fassung gilt nicht als bestätigt."""
    app_einstellungen.speichern(db, {"feature_richtlinie": "1"})
    tag = heute()
    f = _person(db, "Fassung Fritz")
    _hochladen(angemeldet, "Alt", "nein", tag - timedelta(days=100))
    nachweise.kenntnisnahme_eintragen(db, f, tag - timedelta(days=5))
    _hochladen(angemeldet, "Neu", "nein", tag - timedelta(days=10), PDF + b"neu")
    b = nachweise.bericht(db, tag - timedelta(days=30), tag, app_einstellungen.laden(db))
    assert next(s for s in b.stand if s.fahrer.id == f.id).kenntnisnahme_fassung == "Alt"
