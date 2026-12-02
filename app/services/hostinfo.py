"""Kurzinfo zum Server, auf dem der Container läuft (Einstellungen → System): Last und Speicherplatz.

Die Last aus /proc/loadavg ist auch im Container die des ganzen Hosts. Der Speicherplatz ist der des Datenträgers,
auf dem der Ordner `data/` liegt (Uploads, Sicherungen); die Datenbank liegt in einem Docker-Volume, das die App
nicht sieht – liegt es auf demselben Datenträger, ist es in der Belegung enthalten.
"""
import os
import shutil
from pathlib import Path

LOADAVG = Path("/proc/loadavg")
PLATTE_WARNUNG = 90  # Prozent belegt


def kerne() -> int:
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def last(datei: Path = LOADAVG) -> dict | None:
    """Ø-Last über 1, 5 und 15 Minuten und die Zahl der CPU-Kerne; None, wenn nicht lesbar."""
    try:
        werte = [float(x) for x in datei.read_text().split()[:3]]
    except (OSError, ValueError):
        return None
    if len(werte) != 3:
        return None
    k = kerne()
    return {"m1": werte[0], "m5": werte[1], "m15": werte[2], "kerne": k, "hoch": werte[1] > k}


def platte(pfad: str) -> dict | None:
    """Belegung des Datenträgers unter `pfad` (Bytes, Prozent); None, wenn nicht lesbar."""
    try:
        u = shutil.disk_usage(pfad)
    except OSError:
        return None
    if not u.total:
        return None
    prozent = round(u.used / u.total * 100)
    return {"gesamt": u.total, "belegt": u.used, "frei": u.free, "prozent": prozent, "hoch": prozent >= PLATTE_WARNUNG}


def info(pfad: str) -> dict:
    return {"last": last(), "platte": platte(pfad)}
