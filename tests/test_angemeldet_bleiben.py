# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""„Auf diesem Gerät angemeldet bleiben“ (ADR 0039)."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import auth
from app.main import app
from app.models import Aenderung, Benutzer, Geraet
from app.services import geraete

FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:150.0) Gecko/20100101 Firefox/150.0"
PASSWORT = "test-passwort"


def _anmelden(c, bleiben=True):
    antwort = c.post("/login", data={"benutzer": "admin", "passwort": PASSWORT, **({"bleiben": "1"} if bleiben else {})},
                     headers={"User-Agent": FIREFOX}, follow_redirects=False)
    assert antwort.status_code == 303
    return antwort


def _sitzung_abgelaufen(c):
    c.cookies.delete("ladekosten_session")


def _drin(c, pfad="/konto"):
    return c.get(pfad, follow_redirects=False).status_code == 200


@pytest.fixture
def geraet(client):
    _anmelden(client)
    return client


def test_ohne_haken_kein_geraet(client, db):
    _anmelden(client, bleiben=False)
    assert geraete.COOKIE not in client.cookies and db.scalar(select(Geraet)) is None
    _sitzung_abgelaufen(client)
    assert not _drin(client)


def test_bleibt_angemeldet(client, db):
    kopf = next(k for k in _anmelden(client).headers.get_list("set-cookie") if k.startswith(geraete.COOKIE))
    assert "HttpOnly" in kopf and "SameSite=lax" in kopf and f"Max-Age={60 * 86400}" in kopf
    g = db.scalar(select(Geraet))
    assert g.bezeichnung == "Firefox auf Linux" and client.cookies[geraete.COOKIE] not in g.token_hash
    _sitzung_abgelaufen(client)
    assert _drin(client)
    kontexte = db.scalars(select(Aenderung.kontext).where(Aenderung.aktion == "anmeldung")).all()
    assert any("angemeldet geblieben: Firefox auf Linux" in (k or "") for k in kontexte)


def test_login_seite_leitet_weiter(geraet):
    _sitzung_abgelaufen(geraet)
    antwort = geraet.get("/login?weiter=/konto", follow_redirects=False)
    assert antwort.status_code == 303 and antwort.headers["location"] == "/konto"


def test_absenden_nach_abgelaufener_sitzung(geraet, db):
    _sitzung_abgelaufen(geraet)
    geraet.post("/konto/theme", data={"theme": "dunkel"}, follow_redirects=False)
    assert db.scalar(select(Benutzer)).theme == "dunkel" and _drin(geraet)


def test_laeuft_ab_und_verlaengert(geraet, db):
    g = db.scalar(select(Geraet))
    g.zuletzt_am = datetime.now(timezone.utc) - geraete.DAUER + timedelta(hours=1)
    db.commit()
    assert geraete.COOKIE in geraet.get("/konto").headers.get("set-cookie", "")  # laufende Sitzung verlängert
    assert datetime.now(timezone.utc) - g.zuletzt_am < timedelta(minutes=1)
    g.zuletzt_am = datetime.now(timezone.utc) - geraete.DAUER
    db.commit()
    _sitzung_abgelaufen(geraet)
    assert not _drin(geraet) and geraete.COOKIE not in geraet.cookies


def test_falsches_token(client):
    client.cookies.set(geraete.COOKIE, "erfunden")
    assert not _drin(client)


def test_abmelden_vergisst_geraet(geraet, db):
    token = geraet.cookies[geraete.COOKIE]
    geraet.post("/logout")
    assert geraete.COOKIE not in geraet.cookies and db.scalar(select(Geraet)) is None
    geraet.cookies.set(geraete.COOKIE, token)
    assert not _drin(geraet)


def test_anmeldung_ohne_haken_vergisst_altes_geraet(geraet, db):
    _anmelden(geraet, bleiben=False)
    assert geraete.COOKIE not in geraet.cookies and db.scalar(select(Geraet)) is None


def test_einzelnes_geraet_abmelden(geraet, db):
    zweites = TestClient(app)
    _anmelden(zweites)
    assert _drin(zweites)
    zweite_id = max(db.scalars(select(Geraet.id)))
    assert "(dieses Gerät)" in geraet.get("/konto").text
    assert geraet.post(f"/konto/geraete/{zweite_id}/abmelden").status_code == 200
    assert not _drin(zweites) and _drin(geraet)  # auch die laufende Sitzung endet


def test_fremdes_geraet(geraet, db):
    b = Benutzer(benutzername="viktor", name="Viktor", rolle="viewer", passwort_hash="x")
    db.add(b)
    db.flush()
    fremd, _ = geraete.anlegen(db, b, "")
    db.commit()
    assert geraet.post(f"/konto/geraete/{fremd.id}/abmelden").status_code == 404
    assert "Unbekanntes Gerät" not in geraet.get("/konto").text


@pytest.mark.parametrize("pfad, daten", [
    ("/konto/geraete/andere-abmelden", {}),
    ("/konto/passwort", {"aktuell": PASSWORT, "neu": "neues-passwort", "wiederholung": "neues-passwort"})])
def test_ueberall_sonst_abmelden(geraet, db, pfad, daten):
    mit, ohne = TestClient(app), TestClient(app)
    _anmelden(mit)
    _anmelden(ohne, bleiben=False)
    alt = geraet.cookies[geraete.COOKIE]
    assert geraet.post(pfad, data=daten).status_code == 200
    assert not _drin(mit) and not _drin(ohne)
    assert geraet.cookies[geraete.COOKIE] != alt
    _sitzung_abgelaufen(geraet)
    assert _drin(geraet)  # dieses Gerät bleibt angemeldet


def test_deaktiviertes_konto(geraet, db):
    b = Benutzer(benutzername="olga", name="Olga", rolle="operator", passwort_hash="x")
    db.add(b)
    db.flush()
    _, token = geraete.anlegen(db, b, FIREFOX)
    db.commit()
    c = TestClient(app)
    c.cookies.set(geraete.COOKIE, token)
    assert _drin(c)
    geraet.post(f"/benutzer/{b.id}", data={"name": "Olga", "rolle": "operator"})
    assert not _drin(c)
    geraet.post(f"/benutzer/{b.id}", data={"name": "Olga", "rolle": "operator", "aktiv": "on"})
    c.cookies.set(geraete.COOKIE, token)
    assert not _drin(c)  # erneutes Aktivieren belebt das alte Gerät nicht


def test_heikle_seiten_verlangen_passwort(geraet, monkeypatch):
    assert _drin(geraet, "/benutzer")  # gerade mit Passwort angemeldet
    _sitzung_abgelaufen(geraet)
    antwort = geraet.get("/benutzer", follow_redirects=False)
    assert antwort.headers["location"] == "/konto/bestaetigen?weiter=/benutzer"
    assert geraet.get("/benutzer", headers={"HX-Request": "true"}, follow_redirects=False).headers["HX-Redirect"]
    antwort = geraet.get("/einstellungen/backup/x/datei", follow_redirects=False)
    assert antwort.headers["location"] == "/konto/bestaetigen?weiter=/einstellungen%23backup"
    assert geraet.post("/einstellungen/backup/x/loeschen", follow_redirects=False).headers["location"].startswith(
        "/konto/bestaetigen")
    assert _drin(geraet, "/einstellungen")
    falsch = geraet.post("/konto/bestaetigen", data={"passwort": "falsch", "weiter_zu": "/benutzer"})
    assert falsch.status_code == 422 and "Das Passwort stimmt nicht." in falsch.text
    assert not _drin(geraet, "/benutzer")
    richtig = geraet.post("/konto/bestaetigen", data={"passwort": PASSWORT, "weiter_zu": "/benutzer"},
                          follow_redirects=False)
    assert richtig.headers["location"] == "/benutzer" and _drin(geraet, "/benutzer")
    monkeypatch.setattr(auth, "PASSWORT_FRISCH", -1)
    assert not _drin(geraet, "/benutzer")


def test_heikle_seiten_ohne_geraet_wie_bisher(angemeldet, monkeypatch):
    monkeypatch.setattr(auth, "PASSWORT_FRISCH", -1)
    assert _drin(angemeldet, "/benutzer")


def test_bestaetigen_gebremst_und_kein_open_redirect(geraet):
    assert geraet.post("/konto/bestaetigen", data={"passwort": PASSWORT, "weiter_zu": "//boese.example"},
                       follow_redirects=False).headers["location"] == "/"
    for _ in range(10):
        geraet.post("/konto/bestaetigen", data={"passwort": "falsch"})
    assert "Zu viele Fehlversuche" in geraet.post("/konto/bestaetigen", data={"passwort": PASSWORT}).text


@pytest.mark.parametrize("user_agent, name", [
    (FIREFOX, "Firefox auf Linux"), ("", "Unbekanntes Gerät"),
    ("Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/150.0 Safari/537.36 Edg/150.0", "Edge auf Windows"),
    ("Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 Chrome/150.0 Mobile Safari/537.36", "Chrome auf Android"),
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 20_0 like Mac OS X) Version/20.0 Mobile Safari/604.1", "Safari auf iPhone")])
def test_bezeichnung(user_agent, name):
    assert geraete.bezeichnung(user_agent) == name
