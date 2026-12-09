# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Einstellungen → System → Server (services/hostinfo.py): Last und Speicherplatz, roter Punkt bei „Einstellungen“
(nur Admins) und Mail an die Admins ab 75 % – beim Überschreiten und als Entwarnung, Warnung höchstens alle 24 h."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Benutzer, ReportVersand
from app.services import app_einstellungen, hostinfo, mail

JETZT = datetime(2026, 12, 2, 10, 0)
NORMAL = {"last": {"m1": 1.0, "m5": 1.0, "m15": 1.0, "kerne": 8, "prozent": 13, "hoch": False},
          "platte": {"gesamt": 500e9, "belegt": 100e9, "frei": 400e9, "prozent": 20, "hoch": False}}
VOLL = {**NORMAL, "platte": {"gesamt": 500e9, "belegt": 400e9, "frei": 100e9, "prozent": 80, "hoch": True}}


def test_last(tmp_path, monkeypatch):
    monkeypatch.setattr(hostinfo, "kerne", lambda: 4)
    datei = tmp_path / "loadavg"
    datei.write_text("9.00 4.61 3.00 1/234 5678\n")  # Spitze zählt nicht, 15-Minuten-Ø 3,0 von 4 Kernen = 75 %
    assert hostinfo.last(datei) == {"m1": 9.0, "m5": 4.61, "m15": 3.0, "kerne": 4, "prozent": 75, "hoch": True}
    datei.write_text("9.00 4.61 2.90 1/234 5678\n")
    assert hostinfo.last(datei)["hoch"] is False
    datei.write_text("kaputt")
    assert hostinfo.last(datei) is None
    assert hostinfo.last(tmp_path / "fehlt") is None


def test_platte(tmp_path):
    p = hostinfo.platte(str(tmp_path))
    assert p["gesamt"] > 0 and 0 <= p["prozent"] <= 100 and p["frei"] <= p["gesamt"]
    assert hostinfo.platte(str(tmp_path / "fehlt")) is None


def test_zu_hoch():
    assert hostinfo.zu_hoch(NORMAL) == []
    assert hostinfo.zu_hoch(VOLL) == ["Speicherplatz"]
    assert hostinfo.zu_hoch({"last": {**NORMAL["last"], "hoch": True}, "platte": None}) == ["Last"]


def test_anzeige_in_den_einstellungen(angemeldet, monkeypatch):
    monkeypatch.setattr(hostinfo, "info", lambda pfad=None: VOLL)
    seite = angemeldet.get("/einstellungen").text
    assert "<h3>Server</h3>" in seite and "<strong>13 %</strong>" in seite and "8 CPU-Kernen" in seite
    assert '<span class="server-hoch">' in seite and "<strong>80 % belegt</strong></span> – 100,0 GB frei von 500,0 GB" in seite
    monkeypatch.setattr(hostinfo, "info", lambda pfad=None: {"last": None, "platte": None})
    seite = angemeldet.get("/einstellungen").text
    assert "Last nicht lesbar" in seite and "Speicherplatz nicht lesbar" in seite


def test_roter_punkt_nur_fuer_admins(angemeldet, db, monkeypatch):
    monkeypatch.setattr(hostinfo, "info", lambda pfad=None: VOLL)
    seite = angemeldet.get("/ladevorgaenge").text  # angemeldet ist Admin
    assert 'href="/einstellungen#system"' in seite and "Server: Speicherplatz über 75 %" in seite
    admin = db.scalar(select(Benutzer).where(Benutzer.benutzername == "admin"))
    admin.rolle = "operator"
    db.commit()
    assert "Server: Speicherplatz" not in angemeldet.get("/ladevorgaenge").text
    admin.rolle = "admin"
    db.commit()
    monkeypatch.setattr(hostinfo, "info", lambda pfad=None: NORMAL)
    assert "Server: " not in angemeldet.get("/ladevorgaenge").text


@pytest.fixture
def postfach(db, monkeypatch):
    gesendet = []
    app_einstellungen.speichern(db, {"mail_server": "smtp.example.com", "mail_absender": "app@example.com"})
    monkeypatch.setattr(mail, "senden", lambda db_, an, betreff, text, anhaenge=(): gesendet.append(
        {"an": an, "betreff": betreff, "text": text}))
    db.add_all([Benutzer(benutzername="ada", name="Ada Admin", email="ada@example.com", rolle="admin", passwort_hash="x"),
                Benutzer(benutzername="oli", name="Oli Operator", email="oli@example.com", rolle="operator", passwort_hash="x"),
                Benutzer(benutzername="alt", name="Alt Admin", email="alt@example.com", rolle="admin", passwort_hash="x",
                         aktiv=False)])
    db.flush()
    return gesendet


def test_mail_an_admins_mit_entwarnung(db, postfach):
    assert hostinfo.pruefen(db, JETZT, NORMAL) == []  # normal und nichts gemeldet: keine Mail
    assert hostinfo.pruefen(db, JETZT, VOLL) == ["platte:hoch"]
    assert [m["an"] for m in postfach] == ["ada@example.com"]  # nur aktive Admins mit Adresse
    assert postfach[0]["betreff"] == "Ladefalke – Server: Speicherplatz über 75 %"
    assert "80 % belegt (100,0 GB frei von 500,0 GB)" in postfach[0]["text"] and "Hallo Ada Admin" in postfach[0]["text"]
    assert hostinfo.pruefen(db, JETZT + timedelta(minutes=1), VOLL) == []  # bleibt hoch: keine weitere Mail
    assert hostinfo.pruefen(db, JETZT + timedelta(hours=1), NORMAL) == ["platte:normal"]
    assert postfach[-1]["betreff"] == "Ladefalke – Server: Speicherplatz wieder unter 75 %"
    # Pendeln: erneute Warnung erst 24 Stunden nach der letzten
    assert hostinfo.pruefen(db, JETZT + timedelta(hours=2), VOLL) == []
    assert hostinfo.pruefen(db, JETZT + timedelta(hours=3), NORMAL) == []  # nichts zu entwarnen
    assert hostinfo.pruefen(db, JETZT + timedelta(hours=24), VOLL) == ["platte:hoch"]
    assert len(postfach) == 3
    eintraege = db.scalars(select(ReportVersand).where(ReportVersand.art == "server")).all()
    assert len(eintraege) == 3 and all(e.erfolg for e in eintraege)


def test_ohne_mailserver_nichts_gemerkt(db, monkeypatch):
    gesendet = []
    monkeypatch.setattr(mail, "senden", lambda *a, **k: gesendet.append(a))
    assert hostinfo.pruefen(db, JETZT, VOLL) == []
    assert gesendet == [] and hostinfo.status(db) == {}
