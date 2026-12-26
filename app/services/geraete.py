# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""„Auf diesem Gerät angemeldet bleiben“ (ADR 0039): je Gerät ein zufälliges Token im Cookie, in der Datenbank nur
dessen Hash. Gültig DAUER Tage ab der letzten Verwendung. Ein neues Passwort, das Deaktivieren des Kontos, Abmelden
und „Mein Konto → Angemeldete Geräte“ löschen den Eintrag – damit endet auch die laufende Sitzung des Geräts."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Benutzer, Geraet

COOKIE = "ladefalke_geraet"
DAUER = timedelta(days=60)
AUFFRISCHEN = timedelta(hours=12)  # so oft höchstens „zuletzt verwendet“ schreiben (jedes Schreiben leert den Seiten-Cache)

# Reihenfolge zählt: Edge und Opera nennen sich auch Chrome, Chrome auch Safari, Android auch Linux
_BROWSER = (("Edg", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("FxiOS", "Firefox"), ("CriOS", "Chrome"),
            ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SYSTEME = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
            ("Mac OS X", "macOS"), ("CrOS", "ChromeOS"), ("Linux", "Linux"))


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def bezeichnung(user_agent: str) -> str:
    """Name für die Geräteliste, z. B. „Firefox auf Linux“."""
    browser = next((name for teil, name in _BROWSER if teil in user_agent), "Browser")
    system = next((name for teil, name in _SYSTEME if teil in user_agent), None)
    return f"{browser} auf {system}" if system else browser if browser != "Browser" else "Unbekanntes Gerät"


def anlegen(db: Session, b: Benutzer, user_agent: str) -> tuple[Geraet, str]:
    """Neues Gerät; liefert (Gerät, Token für das Cookie). Abgelaufene Geräte (aller Konten) räumt es dabei weg."""
    jetzt = datetime.now(timezone.utc)
    db.execute(delete(Geraet).where(Geraet.zuletzt_am <= jetzt - DAUER))
    token = secrets.token_urlsafe(32)
    g = Geraet(benutzer_id=b.id, token_hash=_hash(token), bezeichnung=bezeichnung(user_agent), angemeldet_am=jetzt,
               zuletzt_am=jetzt)
    db.add(g)
    db.flush()
    return g, token


def gueltig(g: Geraet | None) -> bool:
    return g is not None and g.zuletzt_am > datetime.now(timezone.utc) - DAUER


def finden(db: Session, token: str | None) -> Geraet | None:
    """Gültiges Gerät zu diesem Token, sonst None."""
    if not token:
        return None
    g = db.scalar(select(Geraet).where(Geraet.token_hash == _hash(token)))
    return g if gueltig(g) else None


def auffrischen(g: Geraet) -> bool:
    """Verwendung festhalten (verlängert die Gültigkeit); False, wenn das erst kürzlich geschah."""
    jetzt = datetime.now(timezone.utc)
    if jetzt - g.zuletzt_am < AUFFRISCHEN:
        return False
    g.zuletzt_am = jetzt
    return True


def liste(db: Session, b: Benutzer) -> list[Geraet]:
    return list(db.scalars(select(Geraet).where(Geraet.benutzer_id == b.id,
                                                Geraet.zuletzt_am > datetime.now(timezone.utc) - DAUER)
                           .order_by(Geraet.zuletzt_am.desc(), Geraet.id.desc())))


def token_loeschen(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(Geraet).where(Geraet.token_hash == _hash(token)))


def alle_loeschen(db: Session, b: Benutzer) -> None:
    db.execute(delete(Geraet).where(Geraet.benutzer_id == b.id))
