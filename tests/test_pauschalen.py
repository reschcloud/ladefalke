# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.formatierung import monat, monat_lesen
from app.models import Import, ImportStatus, Ladeart, Pauschale


@pytest.mark.parametrize("text, erwartet", [
    ("2026-09", date(2026, 9, 1)), ("09/2026", date(2026, 9, 1)), ("9.2026", date(2026, 9, 1)), ("", None)])
def test_monat_lesen(text, erwartet):
    assert monat_lesen(text) == erwartet


def test_monat_lesen_ungueltig():
    with pytest.raises(ValueError, match="kein gültiger Monat"):
        monat_lesen("13/2026")


def test_monat_anzeigen():
    assert monat(date(2026, 9, 1)) == "09/2026"


def test_pauschale_crud(angemeldet, db):
    daten = {"monat": "2026-09", "bezeichnung": "Wallbox Teststraße", "kwh": "412,5", "betrag_netto": "49,17",
             "ladeart": "privat", "notiz": "eSolution Home"}
    antwort = angemeldet.post("/import/pauschalen/neu", data=daten)
    assert antwort.status_code == 200
    assert "Pauschale „Wallbox Teststraße“ für 09/2026 angelegt" in antwort.text
    assert "412,500" in antwort.text and "49,17 €" in antwort.text
    p = db.scalar(select(Pauschale).where(Pauschale.bezeichnung == "Wallbox Teststraße"))
    assert (p.monat, p.kwh, p.betrag_netto, p.ladeart.value) == (date(2026, 9, 1), Decimal("412.500"),
                                                                 Decimal("49.17"), "privat")

    # gleicher Monat + Bezeichnung → abgewiesen
    antwort = angemeldet.post("/import/pauschalen/neu", data=daten)
    assert antwort.status_code == 422
    assert "bereits eine Pauschale" in antwort.text

    assert "Folgemonat" not in angemeldet.get("/import").text  # Vorlage-Knopf entfernt
    formular = angemeldet.get(f"/import/pauschalen/{p.id}").text
    assert 'class="bestaetigen-block pauschale-datei" data-ablage>' in formular  # PDF lässt sich hineinziehen
    assert '<label class="ablage-feld">PDF hierher ziehen' in formular

    antwort = angemeldet.post(f"/import/pauschalen/{p.id}", data={**daten, "kwh": "400", "betrag_netto": "-1"})
    assert antwort.status_code == 422
    angemeldet.post(f"/import/pauschalen/{p.id}", data={**daten, "kwh": "400"})
    db.refresh(p)
    assert p.kwh == Decimal("400.000")

    angemeldet.post(f"/import/pauschalen/{p.id}/loeschen")
    assert db.get(Pauschale, p.id) is None


def test_jahresfilter(angemeldet, db):
    db.add_all([Pauschale(monat=date(2025, 12, 1), bezeichnung="Alt", kwh=Decimal(1), betrag_netto=Decimal(1),
                          ladeart="privat"),
                Pauschale(monat=date(2026, 1, 1), bezeichnung="Neu", kwh=Decimal(2), betrag_netto=Decimal(2),
                          ladeart="privat")])
    db.flush()
    antwort = angemeldet.get("/import?pauschalen_jahr=2025")
    assert "Alt" in antwort.text and ">Neu<" not in antwort.text


def test_teil_der_import_seite(angemeldet, db):
    """Pauschalen stehen als Abschnitt auf der Import-Seite; kein eigener Menüpunkt, alte Adresse leitet um."""
    db.add(Pauschale(monat=date(2025, 5, 1), bezeichnung="Wallbox Test", kwh=Decimal(10), betrag_netto=Decimal(5),
                     ladeart="privat"))
    db.flush()
    seite = angemeldet.get("/import?pauschalen_jahr=2025").text
    assert '<details class="klapp-abschnitt" id="pauschalen" open>' in seite and "Wallbox Test" in seite
    assert 'href="/pauschalen"' not in seite  # Menüpunkt entfällt
    alt = angemeldet.get("/pauschalen?jahr=2025", follow_redirects=False)
    assert alt.status_code == 301 and alt.headers["location"] == "/import?pauschalen_jahr=2025#pauschalen"
    antwort = angemeldet.post("/import/pauschalen/neu", data={"monat": "2025-06", "bezeichnung": "Wallbox Test",
                                                              "kwh": "1", "betrag_netto": "1", "ladeart": "privat"},
                              follow_redirects=False)
    assert "/import?pauschalen_jahr=2025#pauschalen" in (antwort.headers.get("location", "")
                                                         + antwort.headers.get("hx-redirect", "") + antwort.text)


def test_anzahl_freiwillig_und_nachtragbar(angemeldet, db):
    """Anzahl der Ladevorgänge: freiwillig, bei bestehenden Pauschalen nachtragbar, nur ganze Zahlen ≥ 0."""
    daten = {"monat": "2026-08", "bezeichnung": "Wallbox Anzahl", "kwh": "100", "betrag_netto": "40",
             "ladeart": "privat"}
    angemeldet.post("/import/pauschalen/neu", data=daten)  # ohne Anzahl (wie Altbestand)
    p = db.scalar(select(Pauschale).where(Pauschale.bezeichnung == "Wallbox Anzahl"))
    assert p.anzahl is None
    seite = angemeldet.get("/import?pauschalen_jahr=2026").text
    assert "Anzahl der Ladevorgänge nachtragen" in seite and "Nicht bei allen Pauschalen" in seite
    formular = angemeldet.get(f"/import/pauschalen/{p.id}").text
    assert 'name="anzahl" value=""' in formular
    for falsch in ("-1", "2,5", "abc"):
        assert angemeldet.post(f"/import/pauschalen/{p.id}", data={**daten, "anzahl": falsch}).status_code == 422
    angemeldet.post(f"/import/pauschalen/{p.id}", data={**daten, "anzahl": " 12 "})
    db.refresh(p)
    assert p.anzahl == 12
    assert 'name="anzahl" value="12"' in angemeldet.get(f"/import/pauschalen/{p.id}").text
    seite = angemeldet.get("/import?pauschalen_jahr=2026").text
    assert "Nicht bei allen Pauschalen" not in seite
    angemeldet.post(f"/import/pauschalen/{p.id}", data={**daten, "anzahl": ""})  # wieder leeren
    db.refresh(p)
    assert p.anzahl is None


def test_import_seite_reihenfolge_und_eingeklappt(angemeldet, db):
    """Hochladen steht immer vor den offenen Vorschauen; Pauschalen eingeklappt, außer ein Jahr wird aufgerufen."""
    db.add(Import(dateiname="offen.csv", datei_pfad="offen.csv", datei_hash="o" * 64, status=ImportStatus.vorschau,
                  ladeart=Ladeart.oeffentlich))
    db.flush()
    seite = angemeldet.get("/import").text
    assert '<details class="klapp-abschnitt" id="pauschalen">' in seite
    assert (seite.index("Laderechnungen hochladen") < seite.index("Offene Vorschauen (1)") < seite.index('id="pauschalen"')
            < seite.index('id="importe"'))
    assert '<details class="klapp-abschnitt" id="pauschalen" open>' in angemeldet.get("/import?pauschalen_jahr=2026").text


PDF = b"%PDF-1.4\n% erfundene Test-Rechnung\n%%EOF\n"


def test_pdf_anhaengen_ersetzen_entfernen(angemeldet, db):
    """PDF-Rechnung: beim Anlegen oder nachträglich, nur abgelegt (nicht gelesen), anzeigbar, ersetz- und
    entfernbar; nicht mehr verwendete Dateien werden gelöscht."""
    from app.services.importe import upload_verzeichnis
    daten = {"monat": "2026-07", "bezeichnung": "Wallbox PDF", "kwh": "50", "betrag_netto": "20", "ladeart": "privat"}
    angemeldet.post("/import/pauschalen/neu", data=daten, files={"datei": ("Rechnung Juli.pdf", PDF, "application/pdf")})
    p = db.scalar(select(Pauschale).where(Pauschale.bezeichnung == "Wallbox PDF"))
    assert p.datei_name == "Rechnung Juli.pdf" and (upload_verzeichnis() / p.datei_pfad).read_bytes() == PDF
    antwort = angemeldet.get(f"/import/pauschalen/{p.id}/datei")
    assert antwort.status_code == 200 and antwort.content == PDF
    assert antwort.headers["content-type"] == "application/pdf" and "inline" in antwort.headers["content-disposition"]
    assert f'/import/pauschalen/{p.id}/datei' in angemeldet.get("/import?pauschalen_jahr=2026").text
    formular = angemeldet.get(f"/import/pauschalen/{p.id}").text
    assert "Rechnung Juli.pdf" in formular and 'class="pdf-miniatur"' in formular and 'id="pdf-ansicht"' in formular
    assert 'class="pdf-miniatur"' not in angemeldet.get("/import/pauschalen/neu").text
    assert angemeldet.get(f"/import/pauschalen/{p.id}/vorschaubild").status_code == 404  # Test-PDF ohne Seite

    # keine PDF → abgewiesen, bisherige bleibt
    antwort = angemeldet.post(f"/import/pauschalen/{p.id}", data=daten, files={"datei": ("x.pdf", b"kein pdf", "application/pdf")})
    assert antwort.status_code == 422 and "Bitte eine PDF-Datei wählen" in antwort.text
    # ersetzen: alte Datei verschwindet
    alt = upload_verzeichnis() / p.datei_pfad
    neu_pdf = PDF + b"% zweite Fassung\n"
    angemeldet.post(f"/import/pauschalen/{p.id}", data=daten, files={"datei": ("korrigiert.pdf", neu_pdf, "application/pdf")})
    db.refresh(p)
    assert p.datei_name == "korrigiert.pdf" and not alt.exists()
    # ohne neue Datei speichern: bleibt
    angemeldet.post(f"/import/pauschalen/{p.id}", data=daten)
    db.refresh(p)
    assert p.datei_name == "korrigiert.pdf"
    # entfernen
    pfad = upload_verzeichnis() / p.datei_pfad
    angemeldet.post(f"/import/pauschalen/{p.id}", data={**daten, "datei_entfernen": "on"})
    db.refresh(p)
    assert p.datei_pfad is None and p.datei_name is None and not pfad.exists()
    assert angemeldet.get(f"/import/pauschalen/{p.id}/datei").status_code == 404


def test_pdf_nachtragen_und_loeschen(angemeldet, db):
    """Bestehende Pauschale ohne PDF: nachtragbar; gleiche Datei bei zwei Pauschalen bleibt, bis keine sie mehr nutzt."""
    from app.services.importe import upload_verzeichnis
    a = Pauschale(monat=date(2026, 5, 1), bezeichnung="A", kwh=Decimal(1), betrag_netto=Decimal(1), ladeart="privat")
    b = Pauschale(monat=date(2026, 6, 1), bezeichnung="B", kwh=Decimal(1), betrag_netto=Decimal(1), ladeart="privat")
    db.add_all([a, b])
    db.flush()
    pdf = PDF + b"% gemeinsam\n"
    for p in (a, b):
        angemeldet.post(f"/import/pauschalen/{p.id}", data={"monat": p.monat.strftime("%Y-%m"), "bezeichnung": p.bezeichnung,
                                                            "kwh": "1", "betrag_netto": "1", "ladeart": "privat"},
                        files={"datei": ("r.pdf", pdf, "application/pdf")})
        db.refresh(p)
    assert a.datei_pfad == b.datei_pfad
    pfad = upload_verzeichnis() / a.datei_pfad
    angemeldet.post(f"/import/pauschalen/{a.id}/loeschen")
    assert pfad.exists()  # B nutzt sie noch
    angemeldet.post(f"/import/pauschalen/{b.id}/loeschen")
    assert not pfad.exists()
