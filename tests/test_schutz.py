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


@pytest.mark.parametrize("methode, adresse, kopf, ziel", [
    ("GET", "/ladevorgaenge?art=alles", {}, "/ladevorgaenge?art=alles"),
    ("POST", "/import/5/bestaetigen", {"referer": "http://testserver/import/5?x=1"}, "/import/5?x=1"),
    ("POST", "/import/5/bestaetigen", {}, "/"),  # nie eine reine POST-Adresse
    ("POST", "/import/5/bestaetigen", {"referer": "https://boese.example/import/5"}, "/"),
    ("GET", "/ladevorgaenge/teil", {"HX-Request": "true", "HX-Current-URL": "http://testserver/aufgaben"}, "/aufgaben")])
def test_nach_ablauf_der_sitzung_zurueck(client, methode, adresse, kopf, ziel):
    from urllib.parse import parse_qs, urlsplit
    antwort = client.request(methode, adresse, headers=kopf, follow_redirects=False)
    login = antwort.headers.get("location") or antwort.headers["HX-Redirect"]
    assert login.startswith("/login?") and parse_qs(urlsplit(login).query)["weiter"] == [ziel]


def test_datei_ablegen_ersetzt_halbe_datei():
    pfad, _ = datei_ablegen("a.csv", b"vollstaendig")
    from app.services.importe import upload_verzeichnis
    datei = upload_verzeichnis() / pfad
    datei.write_bytes(b"voll")  # Abbruch beim Schreiben in einer früheren Version
    datei_ablegen("a.csv", b"vollstaendig")
    assert datei.read_bytes() == b"vollstaendig" and not list(datei.parent.glob(".entsteht-*"))


def test_taktgeber_haengende_aufgabe():
    """Hängt eine Aufgabe, laufen die übrigen weiter; sie selbst startet nicht doppelt."""
    import asyncio
    import threading
    from app.main import taktgeber
    ende, starts, andere = threading.Event(), [], []

    def haengt():
        starts.append(1)
        ende.wait(5)

    def kaputt():
        raise RuntimeError("x")

    async def lauf():
        takt = asyncio.create_task(taktgeber(0.01, ((haengt, "A"), (kaputt, "B"), (lambda: andere.append(1), "C"))))
        while len(andere) < 5:
            await asyncio.sleep(0.01)
        takt.cancel()
        ende.set()
    asyncio.run(asyncio.wait_for(lauf(), 5))
    assert len(starts) == 1 and len(andere) >= 5


def test_datenbankfehler_ohne_werte(db):
    from sqlalchemy.exc import IntegrityError
    from app.services.syslog import _fehler_text
    with pytest.raises(IntegrityError) as e, db.begin_nested():
        db.add_all(Benutzer(benutzername="doppelt", name="Geheim Name", rolle="viewer", passwort_hash="x") for _ in "ab")
        db.flush()
    text = _fehler_text(e.value)
    assert "IntegrityError" in text and "Geheim" not in str(e.value) and "DETAIL" not in text and "\n" not in text


def test_viewer_felder_ausserhalb_des_formulars(angemeldet):
    """Import-Vorschau: Felder mit form="…" gehören über f.elements zum Formular und werden mit gesperrt."""
    seite = angemeldet.get("/import").text
    assert "...f.elements" in seite
