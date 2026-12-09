# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Installationsbezeichnung aus .env (INSTALLATION_NAME): unter dem Logo, im Browser-Tab, in PDF-Reports, im
Mail-Betreff und in Dateinamen; ohne Angabe wie bisher."""
from decimal import Decimal

import pytest

from app.config import einstellungen
from app.formatierung import datei_praefix, schnitt
from app.services import mail
from app.services.auswertung import zeitraum
from app.services.reports import dateiname
from tests.test_mail import MAIL, schein  # noqa: F401


@pytest.fixture
def muster(monkeypatch):
    monkeypatch.setattr(einstellungen(), "installation_name", "Muster GmbH & Söhne")


def test_ohne_bezeichnung(client):
    assert einstellungen().installation_name == ""
    assert '<p class="login-herkunft">resch.cloud</p>' in client.get("/login").text
    assert datei_praefix() == "ladefalke" and mail.mit_installation("Ladefalke – X") == "Ladefalke – X"


def test_mit_bezeichnung(muster, angemeldet):  # vor der Anmeldung (die rendert das Dashboard)
    seite = angemeldet.get("/").text
    assert "<small>resch.cloud</small>" in seite  # Logo unverändert
    assert '<li class="installation" title="Muster GmbH &amp; Söhne">Muster GmbH &amp; Söhne</li>' in seite
    assert "· Muster GmbH &amp; Söhne · Ladefalke</title>" in seite
    assert datei_praefix() == "ladefalke-muster-gmbh-sohne"
    assert dateiname(zeitraum("monat", 2026, 9), "zusammenfassung") == "ladefalke-muster-gmbh-sohne-zusammenfassung-09-2026.pdf"
    antwort = angemeldet.get("/auswertungen/export/gesamt.csv?art=monat&jahr=2026&nr=9")
    assert 'filename="ladefalke-muster-gmbh-sohne-' in antwort.headers["content-disposition"]
    assert mail.mit_installation("Ladefalke – Testmail") == "Ladefalke (Muster GmbH & Söhne) – Testmail"
    assert mail.mit_installation("Dein Ladereport Q3 2026") == "Dein Ladereport Q3 2026 (Muster GmbH & Söhne)"


def test_login_mit_bezeichnung(client, muster):
    seite = client.get("/login").text
    assert '<p class="login-herkunft">resch.cloud</p>' in seite and ">Muster GmbH &amp; Söhne</p>" in seite


def test_mail_betreff_und_absender(muster, angemeldet, db, schein):  # noqa: F811
    angemeldet.post("/einstellungen", data=MAIL)  # Absendername „Ladefalke“ (Standard)
    mail.senden(db, "anna@example.com", "Ladefalke – Testmail", "Hallo")
    [(_, nachricht)] = schein.gesendet
    assert nachricht["Subject"] == "Ladefalke (Muster GmbH & Söhne) – Testmail"
    assert "Ladefalke (Muster GmbH & S" in str(nachricht["From"])


def test_schnitt_pro_tag():
    assert [schnitt(Decimal(x)) for x in ("0.033", "0.1", "2.345", "0")] == ["0,03", "0,1", "2,3", "0,0"]


def test_lange_bezeichnung_gekuerzt(monkeypatch, client):
    """Anzeige höchstens 30 Zeichen mit „…“, Tooltip, Betreff und Dateinamen mit vollem Namen."""
    from app.formatierung import installation_kurz
    lang = "Allgemeine Elektromobilitäts-Fuhrpark-Verwaltungsgesellschaft m.b.H."
    monkeypatch.setattr(einstellungen(), "installation_name", lang)
    assert installation_kurz() == lang[:29] + "…" and len(installation_kurz()) == 30
    assert mail.mit_installation("Ladefalke – X") == f"Ladefalke ({lang}) – X"
    seite = client.get("/login").text
    assert f'title="{lang}">{lang[:29]}…</p>' in seite
