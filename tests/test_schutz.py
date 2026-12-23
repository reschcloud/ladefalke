# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Schutz (ADR 0035): Sicherheits-Header, Dateitypen und Größe beim Hochladen, sichere Auslieferung, Sitzungen nach
einem Passwortwechsel, Anmeldebremse."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import schutz
from app.main import app
from app.models import Aenderung, Benutzer, Import, ImportStatus, Ladeart
from app.services import anmeldebremse
from app.services.importe import datei_ablegen
from tests.test_import import CSV

HTML = b"<script>alert(1)</script>"


def test_kopfzeilen(client):
    antwort = client.get("/login")
    assert "default-src 'self'" in antwort.headers["content-security-policy"]
    assert antwort.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("name, inhalt", [("rechnung.html", HTML), ("rechnung.pdf", HTML), ("bild.svg", b"<svg/>"),
                                          ("daten.csv", b"a\0b")])
def test_nur_pdf_und_csv(angemeldet, db, name, inhalt):
    antwort = angemeldet.post("/import", files={"datei_upload": (name, inhalt, "text/html")})
    assert antwort.status_code == 422 and "Nur PDF- und CSV-Dateien" in antwort.text
    assert db.scalar(select(Import)) is None


@pytest.mark.parametrize("name, inhalt, typ, art", [
    ("alt.html", HTML, "application/octet-stream", "attachment"),  # Bestand von vor der Prüfung
    ("getarnt.pdf", HTML, "application/octet-stream", "attachment"),
    ("export.csv", HTML, "text/plain", "inline"),  # Text, nie als HTML
    ("rechnung.pdf", b"%PDF-1.4\n", "application/pdf", "inline")])
def test_auslieferung_nach_inhalt(angemeldet, db, name, inhalt, typ, art):
    pfad, hash_ = datei_ablegen(name, inhalt)
    imp = Import(dateiname=name, datei_pfad=pfad, datei_hash=hash_, ladeart=Ladeart.oeffentlich,
                 status=ImportStatus.abgeschlossen, warnungen=[])
    db.add(imp)
    db.commit()
    antwort = angemeldet.get(f"/import/{imp.id}/datei?anzeigen=1")
    assert antwort.headers["content-type"].startswith(typ) and antwort.headers["x-content-type-options"] == "nosniff"
    assert antwort.headers["content-disposition"].startswith(art)
    assert ("content-security-policy" in antwort.headers) is (typ != "application/pdf")


def test_groessengrenzen(client, monkeypatch):
    # ohne Anmeldung: nicht einmal einlesen
    gross = {"datei": ("x.pdf", b"%PDF-" + b"x" * schutz.ANFRAGE_MAX_ANONYM, "application/pdf")}
    antwort = client.post("/import/pauschalen/neu", files=gross, follow_redirects=False)
    assert antwort.status_code == 303 and antwort.headers["location"] == "/login"
    # ohne Längenangabe (chunked): beim Lesen mitgezählt
    antwort = client.post("/login", content=(b"x" * 10_000 for _ in range(20)),
                          headers={"content-type": "application/x-www-form-urlencoded"})
    assert antwort.status_code == 413
    client.post("/login", data={"benutzer": "admin", "passwort": "test-passwort"})
    monkeypatch.setattr(schutz, "ANFRAGE_MAX", 100_000)
    assert client.post("/import/pauschalen/neu", files={"datei": ("x.pdf", b"x" * 200_000)}).status_code == 413
    monkeypatch.setattr(schutz, "DATEI_MAX", 100)
    antwort = client.post("/import", files={"datei_upload": ("oktober.csv", CSV, "text/csv")})
    assert antwort.status_code == 422 and "zu groß" in antwort.text


def test_passwortwechsel_beendet_andere_sitzungen(angemeldet, db):
    admin = db.scalar(select(Benutzer).where(Benutzer.benutzername == "admin"))
    anderes = TestClient(app)
    anderes.post("/login", data={"benutzer": "admin", "passwort": "test-passwort"})
    assert anderes.get("/konto", follow_redirects=False).status_code == 200
    angemeldet.post("/konto/passwort", data={"aktuell": "test-passwort", "neu": "neues-passwort", "wiederholung": "neues-passwort"})
    assert angemeldet.get("/konto", follow_redirects=False).status_code == 200  # die eigene bleibt
    assert anderes.get("/konto", follow_redirects=False).status_code == 303
    # vom Admin zurückgesetzt, auch am eigenen Konto
    angemeldet.post(f"/benutzer/{admin.id}/passwort", data={"passwort": "noch-ein-neues", "wiederholung": "noch-ein-neues"})
    assert angemeldet.get("/konto", follow_redirects=False).status_code == 200


def test_anmeldebremse(client, db):
    falsch = {"benutzer": "admin", "passwort": "falsch"}
    for _ in range(anmeldebremse.JE_KONTO):
        assert "Benutzername oder Passwort falsch" in client.post("/login", data=falsch).text
    antwort = client.post("/login", data={"benutzer": "Admin ", "passwort": "test-passwort"})
    assert antwort.status_code == 422 and "Zu viele Fehlversuche – bitte in 15 Minuten" in antwort.text
    assert anmeldebremse.gesperrt("10.0.0.9", "admin") == 0  # andere Adresse: nicht ausgesperrt


def test_anmeldebremse_zeit():
    for i in range(anmeldebremse.JE_KONTO):
        anmeldebremse.fehlversuch("a", "x", jetzt=1000.0 + i)
    assert anmeldebremse.gesperrt("a", "x", jetzt=1010.0) == 15
    assert anmeldebremse.gesperrt("a", "x", jetzt=1000.0 + anmeldebremse.FENSTER) == 0
    anmeldebremse.zuruecksetzen()
    for i in range(anmeldebremse.JE_ADRESSE):  # viele Konten durchprobiert
        anmeldebremse.fehlversuch("a", f"k{i}", jetzt=1000.0)
    assert anmeldebremse.gesperrt("a", "neu", jetzt=1001.0) == 15 and not anmeldebremse.gesperrt("b", "neu", jetzt=1001.0)


def test_adresse_nicht_aus_dem_header(client, db):
    antwort = client.post("/login", data={"benutzer": "admin", "passwort": "falsch"},
                          headers={"X-Forwarded-For": "6.6.6.6" + "9" * 400})
    assert antwort.status_code == 422
    eintrag = db.scalar(select(Aenderung).where(Aenderung.aktion == "anmeldung_fehlgeschlagen"))
    assert eintrag.kontext == "von testclient"
