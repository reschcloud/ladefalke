# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Kurzinfo zum Server, auf dem der Container läuft (Einstellungen → System): Last und Speicherplatz – mit Warnung.

Die Last aus /proc/loadavg ist auch im Container die des ganzen Hosts; als Prozent zählt der Ø der letzten
15 Minuten im Verhältnis zur Zahl der CPU-Kerne (kurze Spitzen lösen nichts aus). Der Speicherplatz ist der des
Datenträgers, auf dem der Ordner `data/` liegt (Uploads, Sicherungen); die Datenbank liegt in einem Docker-Volume,
das die App nicht sieht – liegt es auf demselben Datenträger, ist es in der Belegung enthalten.

Ab GRENZE Prozent gilt ein Wert als zu hoch: roter Punkt bei „Einstellungen“ (nur Admins) und – über den Taktgeber,
jede Minute geprüft – eine Mail an alle aktiven Admins mit Adresse. Je Art (Last, Speicherplatz) eine Mail beim
Überschreiten und eine Entwarnung, sobald der Wert wieder darunter liegt; eine weitere Warnung derselben Art erst
24 Stunden nach der letzten, damit ein Pendeln um die Grenze nicht dauernd mailt.
"""
import json
import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Benutzer, Einstellung

log = logging.getLogger(__name__)

LOADAVG = Path("/proc/loadavg")
GRENZE = 75  # Prozent (Last: 15-Minuten-Ø je CPU-Kern; Speicherplatz: belegt)
WARNUNG_ABSTAND = timedelta(hours=24)
STATUS = "hostinfo_status"  # Einstellung: je Art zuletzt gemeldeter Zustand und Zeit der letzten Warnung
ARTEN = {"last": "Last", "platte": "Speicherplatz"}


def kerne() -> int:
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def last(datei: Path = LOADAVG) -> dict | None:
    """Ø-Last über 1, 5 und 15 Minuten, Zahl der CPU-Kerne und Auslastung in % (15-Minuten-Ø); None, wenn nicht lesbar."""
    try:
        werte = [float(x) for x in datei.read_text().split()[:3]]
    except (OSError, ValueError):
        return None
    if len(werte) != 3:
        return None
    k = kerne()
    prozent = round(werte[2] / k * 100)
    return {"m1": werte[0], "m5": werte[1], "m15": werte[2], "kerne": k, "prozent": prozent, "hoch": prozent >= GRENZE}


def platte(pfad: str) -> dict | None:
    """Belegung des Datenträgers unter `pfad` (Bytes, Prozent); None, wenn nicht lesbar."""
    try:
        u = shutil.disk_usage(pfad)
    except OSError:
        return None
    if not u.total:
        return None
    prozent = round(u.used / u.total * 100)
    return {"gesamt": u.total, "belegt": u.used, "frei": u.free, "prozent": prozent, "hoch": prozent >= GRENZE}


def _pfad() -> str:
    from app.config import einstellungen
    return einstellungen().upload_dir


def info(pfad: str | None = None) -> dict:
    return {"last": last(), "platte": platte(pfad or _pfad())}


def zu_hoch(werte: dict | None = None) -> list[str]:
    """Namen der Werte über der Grenze („Last“, „Speicherplatz“) – für den roten Punkt bei „Einstellungen“."""
    werte = werte if werte is not None else info()
    return [name for art, name in ARTEN.items() if (werte.get(art) or {}).get("hoch")]


# ------------------------------------------------------------------ Mail an die Admins (Taktgeber)

def status(db: Session) -> dict:
    e = db.get(Einstellung, STATUS)
    try:
        return json.loads(e.wert) if e and e.wert else {}
    except ValueError:
        return {}


def beschreibung(art: str, w: dict) -> str:
    if art == "last":
        return (f"Last {w['prozent']} % (Ø 15 Minuten {w['m15']:.2f} bei {w['kerne']} CPU-Kernen; "
                f"1 / 5 Minuten: {w['m1']:.2f} / {w['m5']:.2f})").replace(".", ",")
    return (f"Speicherplatz {w['prozent']} % belegt ({w['frei'] / 1e9:.1f} GB frei von {w['gesamt'] / 1e9:.1f} GB)"
            .replace(".", ","))


def mail_text(name: str, art: str, w: dict, hoch: bool, gruss: str) -> tuple[str, str]:
    titel = ARTEN[art]
    if hoch:
        betreff = f"Ladefalke – Server: {titel} über {GRENZE} %"
        kern = (f"auf dem Server, auf dem Ladefalke läuft, ist die {titel} über {GRENZE} %: {beschreibung(art, w)}.",
                "Bitte nachsehen – Details unter Einstellungen → System → Server."
                + (" Wird der Platz knapp, können z. B. alte Sicherungen gelöscht werden (Einstellungen → Backup)."
                   if art == "platte" else ""))
    else:
        betreff = f"Ladefalke – Server: {titel} wieder unter {GRENZE} %"
        kern = (f"Entwarnung: Die {titel} auf dem Server ist wieder unter {GRENZE} %: {beschreibung(art, w)}.",)
    text = [f"Hallo {name},", "", *kern, "",
            "Du bekommst diese Mail, weil du in Ladefalke Admin bist.", "", "Viele Grüße", gruss]
    return betreff, "\n".join(text)


def pruefen(db: Session, jetzt: datetime, werte: dict | None = None) -> list[str]:
    """Zustand je Art mit dem zuletzt gemeldeten vergleichen und bei Wechsel die Admins benachrichtigen.
    Liefert die gesendeten Meldungen („last:hoch“, „platte:normal“ …)."""
    from app.services import app_einstellungen, mail
    from app.services.versand import _gruss, _protokoll, fehlergrund, stand_heute
    werte = werte if werte is not None else info()
    st = status(db)
    if mail.konfiguration(db).fehlt:
        return []  # ohne Mailserver nichts merken – sobald er eingerichtet ist, wird gemeldet
    gemeldet = []
    for art in ARTEN:
        w = werte.get(art)
        if w is None:
            continue
        vorher = st.get(art, {})
        if w["hoch"] == vorher.get("hoch", False):
            continue
        if w["hoch"] and vorher.get("warnung") and jetzt - datetime.fromisoformat(vorher["warnung"]) < WARNUNG_ABSTAND:
            continue  # zu kurz nach der letzten Warnung: erst nach 24 Stunden wieder
        admins = db.scalars(select(Benutzer).where(Benutzer.rolle == "admin", Benutzer.aktiv,
                                                   Benutzer.email.is_not(None)).order_by(Benutzer.name)).all()
        stand = stand_heute(jetzt.date())
        # vor dem Versand merken: _protokoll speichert je Mail, nach einem Abbruch gibt es keine zweite Meldung
        st[art] = {"hoch": w["hoch"], "warnung": jetzt.isoformat(timespec="seconds") if w["hoch"] else vorher.get("warnung")}
        app_einstellungen.speichern(db, {STATUS: json.dumps(st)})
        for b in admins:
            betreff, text = mail_text(b.name, art, w, w["hoch"], _gruss(db))
            try:
                mail.senden(db, b.email, betreff, text)
            except Exception as fehler:  # noqa: BLE001
                _protokoll(db, "server", stand, b.name, b.email, False, fehlergrund(db, fehler), "automatisch", None,
                           benutzer_id=b.id)
                continue
            _protokoll(db, "server", stand, b.name, b.email, True, None, "automatisch", None, benutzer_id=b.id)
        gemeldet.append(f"{art}:{'hoch' if w['hoch'] else 'normal'}")
    return gemeldet


def automatisch_pruefen() -> None:
    """Vom Taktgeber minütlich aufgerufen."""
    from app.config import jetzt_lokal
    from app.db import SessionLocal
    with SessionLocal() as db:
        try:
            if gemeldet := pruefen(db, jetzt_lokal()):
                log.warning("Server-Warnung an die Admins: %s", ", ".join(gemeldet))
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
            log.exception("Server-Prüfung fehlgeschlagen")
