# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Anmeldung und Rechte (SPEC Abschnitt 8): Benutzer mit Rolle aus der Datenbank (services/benutzer.py).

Die Sitzung speichert nur die Benutzer-ID und den Sitzungsstand (ein neues Passwort beendet ältere Sitzungen); Rolle und Aktiv-Status werden bei jeder Anfrage frisch gelesen.
„Angemeldet bleiben“ (ADR 0039, services/geraete.py): Fehlt eine gültige Sitzung, beginnt das Geräte-Cookie eine neue;
solche Sitzungen verlangen für heikle Seiten das Passwort (`passwort_frisch`).
Durchsetzung auf dem Server: Viewer dürfen nichts ändern (jede Anfrage außer GET/HEAD wird abgewiesen, ausgenommen
Abmelden und das eigene Konto); Einstellungen und Benutzerverwaltung nur für Admins.
"""
import time
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import einstellungen
from app.db import get_db
from app.models import Benutzer, Geraet
from app.services import anmeldebremse, benutzer as benutzer_service, geraete, protokoll
from app.web import meldung, render, weiter, weiter as weiter_zu_seite  # „weiter“ ist in login_formular ein Parameter

router = APIRouter()

# Ändernde Anfragen, die auch Viewer stellen dürfen (eigenes Konto, Abmelden)
FUER_ALLE = ("/logout", "/konto/")
# So lange (Sekunden) gilt eine Passworteingabe auf einem Gerät, das angemeldet bleibt, für heikle Seiten
PASSWORT_FRISCH = 3600


class NichtAngemeldet(Exception):
    pass


class KeineBerechtigung(Exception):
    pass


class PasswortNoetig(Exception):
    pass


def sitzung_beginnen(request: Request, b: Benutzer, geraet: Geraet | None = None, mit_passwort: bool = True) -> None:
    """Sitzung für dieses Konto neu beginnen (Anmeldung, eigenes Passwort geändert, Gerät bleibt angemeldet)."""
    request.session.clear()
    request.session["benutzer_id"], request.session["stand"] = b.id, b.sitzungsstand
    if geraet is not None:
        request.session["geraet"] = geraet.id
    if mit_passwort:
        request.session["passwort_um"] = int(time.time())


def geraet_merken(request: Request, db: Session, b: Benutzer) -> Geraet:
    """Auf diesem Gerät angemeldet bleiben: Eintrag anlegen, Cookie mit der Antwort setzen (`geraet_cookie_setzen`)."""
    g, request.state.geraet_cookie = geraete.anlegen(db, b, request.headers.get("user-agent", ""))
    return g


def geraet_vergessen(request: Request, db: Session) -> None:
    """Gerät dieses Browsers löschen (Abmelden, Anmeldung ohne Häkchen), auch wenn es einem anderen Konto gehört."""
    if token := request.cookies.get(geraete.COOKIE):
        geraete.token_loeschen(db, token)
        request.state.geraet_cookie = ""


def sitzung_erneuern(request: Request, db: Session, b: Benutzer) -> None:
    """Nach `benutzer.sitzungen_beenden` für das eigene Konto: hier angemeldet bleiben, überall sonst nicht mehr."""
    passwort_um = request.session.get("passwort_um")
    g = geraet_merken(request, db, b) if request.session.get("geraet") else None
    db.commit()
    sitzung_beginnen(request, b, g, mit_passwort=False)
    if passwort_um:
        request.session["passwort_um"] = passwort_um


def geraet_cookie_setzen(request: Request, antwort: Response) -> None:
    """Aus der Middleware (main.py): Cookie setzen oder verlängern, bei leerem Wert löschen."""
    token = getattr(request.state, "geraet_cookie", None)
    if token is None:
        return
    merkmale = dict(path="/", httponly=True, samesite="lax", secure=einstellungen().cookie_secure)
    if token:
        antwort.set_cookie(geraete.COOKIE, token, max_age=int(geraete.DAUER.total_seconds()), **merkmale)
    else:
        antwort.delete_cookie(geraete.COOKIE, **merkmale)


def _ueber_geraet_anmelden(request: Request, db: Session) -> Benutzer | None:
    """Keine gültige Sitzung: über das Geräte-Cookie eine neue beginnen (ohne Passwort)."""
    token = request.cookies.get(geraete.COOKIE)
    if not token:
        return None
    g = geraete.finden(db, token)
    b = db.get(Benutzer, g.benutzer_id) if g else None
    if b is None or not b.aktiv:
        request.state.geraet_cookie = ""
        return None
    geraete.auffrischen(g)
    request.state.geraet_cookie = token
    b.letzte_anmeldung = datetime.now(timezone.utc)
    herkunft = _herkunft(request)
    protokoll.eintragen(db, "anmeldung", "anmeldung", f"{b.name} ({b.benutzername})", b.id, wer=(b.id, b.name),
                        kontext_text=f"{herkunft + ', ' if herkunft else ''}angemeldet geblieben: {g.bezeichnung}")
    db.commit()
    sitzung_beginnen(request, b, g, mit_passwort=False)
    return b


def _aus_sitzung(request: Request, db: Session) -> Benutzer | None:
    b = db.get(Benutzer, request.session.get("benutzer_id") or 0)
    # Sitzungen von vor Migration 0046 haben keinen Stand: gelten bis zum nächsten Passwortwechsel
    if b is None or not b.aktiv or request.session.get("stand", 0) != b.sitzungsstand:
        return None
    if geraet_id := request.session.get("geraet"):
        g = db.get(Geraet, geraet_id)
        if g is None or g.benutzer_id != b.id:  # Gerät unter „Mein Konto“ abgemeldet
            return None
        if geraete.auffrischen(g):
            db.commit()
            request.state.geraet_cookie = request.cookies.get(geraete.COOKIE)  # Laufzeit im Browser verlängern
    return b


def login_erforderlich(request: Request, db: Session = Depends(get_db)) -> Benutzer:
    """Angemeldeter, aktiver Benutzer (in request.state.benutzer); Viewer dürfen nur lesen."""
    b = _aus_sitzung(request, db) or _ueber_geraet_anmelden(request, db)
    if b is None:
        request.session.clear()
        raise NichtAngemeldet()
    request.state.benutzer = b
    protokoll.setzen(db, b)  # Änderungsprotokoll: wer ändert
    if request.method not in ("GET", "HEAD") and not benutzer_service.darf(b, "schreiben") \
            and not request.url.path.startswith(FUER_ALLE):
        raise KeineBerechtigung()
    return b


def admin_fuer_aenderungen(request: Request) -> None:
    """Nach login_erforderlich: lesen dürfen alle, ändern (alles außer GET/HEAD) nur Admins – z. B. MSP."""
    if request.method not in ("GET", "HEAD"):
        admin_erforderlich(request)


def admin_erforderlich(request: Request) -> None:
    """Nach login_erforderlich: Einstellungen und Benutzerverwaltung."""
    if not benutzer_service.darf(getattr(request.state, "benutzer", None), "verwalten"):
        raise KeineBerechtigung()


def passwort_frisch(request: Request) -> None:
    """Nach login_erforderlich: heikle Seiten (Benutzerverwaltung, Sicherungen). Auf einem Gerät, das angemeldet
    bleibt, muss das Passwort vor Kurzem eingegeben worden sein – sonst genügte ein unbeaufsichtigtes Gerät."""
    if request.session.get("geraet") and time.time() - request.session.get("passwort_um", 0) > PASSWORT_FRISCH:
        raise PasswortNoetig()


def passwort_noetig_behandeln(request: Request, exc: PasswortNoetig) -> Response:
    pfad = request.url.path
    if pfad.startswith("/einstellungen/backup/"):
        seite = "/einstellungen#backup"  # nicht direkt zum Download: der ließe die Seite „Passwort bestätigen“ stehen
    elif request.method == "GET":
        seite = pfad + (f"?{request.url.query}" if request.url.query else "")
    else:
        seite = _seite(request)
    if request.method != "GET" or pfad.startswith("/einstellungen/backup/"):
        meldung(request, "Nach der Bestätigung bitte die Aktion wiederholen.")
    ziel = "/konto/bestaetigen?weiter=" + quote(seite)
    if request.headers.get("HX-Request"):
        return Response(status_code=200, headers={"HX-Redirect": ziel})
    return weiter(ziel)


def _seite(request: Request) -> str:
    """Seite, auf der die Person war: bei htmx und beim Absenden eines Formulars die Ausgangsseite (die Adresse selbst
    ist dann nur ein Ausschnitt bzw. nimmt nur POST an), sonst die aufgerufene. Nur Adressen dieser App."""
    if request.method in ("GET", "HEAD") and not request.headers.get("HX-Request"):
        return request.url.path + (f"?{request.url.query}" if request.url.query else "")
    seite = urlsplit(request.headers.get("HX-Current-URL") or request.headers.get("referer") or "")
    if seite.netloc != request.headers.get("host"):
        return "/"
    return sicheres_ziel(seite.path + (f"?{seite.query}" if seite.query else ""))


def nicht_angemeldet_behandeln(request: Request, exc: NichtAngemeldet) -> Response:
    ziel = "/login?weiter=" + quote(_seite(request))
    if request.headers.get("HX-Request"):
        return Response(status_code=200, headers={"HX-Redirect": ziel})
    return weiter(ziel)


def keine_berechtigung_behandeln(request: Request, exc: KeineBerechtigung) -> Response:
    if request.headers.get("HX-Request"):  # htmx tauscht 403 nicht ein – auf die Hinweisseite umleiten
        return Response(status_code=200, headers={"HX-Redirect": "/keine-berechtigung"})
    return render(request, "keine_berechtigung.html", {}, 403)


def sicheres_ziel(ziel: str | None) -> str:
    # Nur lokale Pfade zulassen (kein Open Redirect)
    if ziel and ziel.startswith("/") and not ziel.startswith("//"):
        return ziel
    return "/"


@router.get("/login")
def login_formular(request: Request, weiter: str = "/", db: Session = Depends(get_db)):
    if benutzer_service.ersteinrichtung_offen(db):
        return weiter_zu_seite("/einrichten")
    if _ueber_geraet_anmelden(request, db):
        return weiter_zu_seite(sicheres_ziel(weiter))
    return render(request, "login.html", {"weiter": weiter})


# ------------------------------------------------------------------ Ersteinrichtung: ersten Admin im Browser anlegen
# Nur solange es keine Benutzer:innen gibt und kein ADMIN_PASSWORD gesetzt ist (services/benutzer.py). Wer zuerst
# kommt, legt den Admin an – deshalb gleich nach der Installation erledigen (setup.sh legt ihn selbst an).

def _einrichten_formular(request: Request, werte: dict, fehler: dict | None = None, status_code: int = 200):
    return render(request, "einrichten.html", {"werte": werte, "fehler": fehler or {},
                                               "mindestlaenge": benutzer_service.MINDESTLAENGE}, status_code)


@router.get("/einrichten")
def einrichten_formular(request: Request, db: Session = Depends(get_db)):
    if not benutzer_service.ersteinrichtung_offen(db):
        return weiter_zu_seite("/login")
    return _einrichten_formular(request, {"benutzername": "admin", "name": ""})


@router.post("/einrichten")
def einrichten(request: Request, benutzername: str = Form(""), name: str = Form(""), passwort: str = Form(""),
               wiederholung: str = Form(""), db: Session = Depends(get_db)):
    db.execute(text("SELECT pg_advisory_xact_lock(4711)"))  # zwei gleichzeitige Versuche: nur einer legt an
    if not benutzer_service.ersteinrichtung_offen(db):
        return weiter_zu_seite("/login")
    werte = {"benutzername": benutzername.strip(), "name": name.strip()}
    fehler = {}
    if not werte["benutzername"] or len(werte["benutzername"]) > 80:
        fehler["benutzername"] = "Bitte einen Benutzernamen angeben (höchstens 80 Zeichen)."
    if len(werte["name"]) > 200:
        fehler["name"] = "Höchstens 200 Zeichen."
    if text_fehler := benutzer_service.passwort_fehler(passwort, wiederholung):
        fehler["passwort"] = text_fehler
    if fehler:
        return _einrichten_formular(request, werte, fehler, 422)
    b = Benutzer(benutzername=werte["benutzername"], name=werte["name"] or werte["benutzername"], rolle="admin",
                 passwort_hash=benutzer_service.passwort_hash(passwort))
    db.add(b)
    db.flush()
    protokoll.setzen(db, b)
    protokoll.eintragen(db, "anmeldung", "anmeldung", f"{b.name} ({b.benutzername})", b.id,
                        kontext_text=_herkunft(request))
    db.commit()
    sitzung_beginnen(request, b)
    return weiter_zu_seite("/")


@router.post("/login")
def login(request: Request, benutzer: str = Form(""), passwort: str = Form(""), weiter_zu: str = Form("/"),
          bleiben: str = Form(""), db: Session = Depends(get_db)):
    adresse, name = _adresse(request), benutzer.strip()[:80] or "(leer)"

    def abgelehnt(fehler: str):
        return render(request, "login.html", {"weiter": weiter_zu, "benutzer": benutzer, "bleiben": bleiben,
                                             "fehler": fehler}, 422)
    if minuten := anmeldebremse.gesperrt(adresse, name):
        return abgelehnt(f"Zu viele Fehlversuche – bitte in {minuten} Minute{'n' if minuten != 1 else ''} erneut versuchen.")
    b = benutzer_service.anmelden(db, benutzer, passwort)
    if b is None:
        anmeldebremse.fehlversuch(adresse, name)
        protokoll.eintragen(db, "anmeldung_fehlgeschlagen", "anmeldung", name, wer=(None, name),
                            kontext_text=_herkunft(request))
        db.commit()  # ggf. eingerichteten ersten Admin behalten
        return abgelehnt("Benutzername oder Passwort falsch.")
    anmeldebremse.erfolg(adresse, name)
    protokoll.setzen(db, b)
    protokoll.eintragen(db, "anmeldung", "anmeldung", f"{b.name} ({b.benutzername})", b.id,
                        kontext_text=_herkunft(request))
    geraet_vergessen(request, db)  # altes Cookie dieses Browsers, evtl. von einem anderen Konto
    g = geraet_merken(request, db, b) if bleiben else None
    db.commit()
    sitzung_beginnen(request, b, g)
    return weiter(sicheres_ziel(weiter_zu))


def passwort_bestaetigen(request: Request, db: Session, b: Benutzer, passwort: str) -> str | None:
    """Passwort des angemeldeten Kontos erneut prüfen (mit Anmeldebremse); liefert den Fehlertext oder None."""
    adresse = _adresse(request)
    if minuten := anmeldebremse.gesperrt(adresse, b.benutzername):
        return f"Zu viele Fehlversuche – bitte in {minuten} Minute{'n' if minuten != 1 else ''} erneut versuchen."
    if not benutzer_service.passwort_pruefen(passwort, b.passwort_hash):
        anmeldebremse.fehlversuch(adresse, b.benutzername)
        protokoll.eintragen(db, "anmeldung_fehlgeschlagen", "anmeldung", f"{b.name} ({b.benutzername})", b.id,
                            kontext_text="Passwort bestätigen")
        db.commit()
        return "Das Passwort stimmt nicht."
    anmeldebremse.erfolg(adresse, b.benutzername)
    request.session["passwort_um"] = int(time.time())
    return None


def _adresse(request: Request) -> str:
    """Adresse der Anfrage. Hinter einem Reverse Proxy (TLS=aus) setzt uvicorn hier die weitergereichte ein, aber nur
    von den Adressen in FORWARDED_ALLOW_IPS – den Header selbst zu lesen hieße, jeder Angabe zu glauben."""
    return (request.client.host if request.client else "")[:60]


def _herkunft(request: Request) -> str | None:
    """Adresse der Anfrage für das Protokoll."""
    adresse = _adresse(request)
    return f"von {adresse}" if adresse else None


@router.post("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    geraet_vergessen(request, db)
    db.commit()
    request.session.clear()
    return weiter("/login")
