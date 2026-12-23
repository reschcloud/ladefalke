# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Bremse gegen das Durchprobieren von Passwörtern (ADR 0035): Nach zu vielen Fehlversuchen von einer Adresse ist die
Anmeldung von dort eine Zeit lang gesperrt – je Konto und insgesamt. Bewusst nie das Konto für alle Adressen: sonst
könnte jede:r im Netz andere aussperren. Nur im Speicher (die App läuft als ein Prozess); ein Neustart setzt zurück."""
import threading
import time

FENSTER = 15 * 60  # Sekunden, in denen Fehlversuche zählen
JE_KONTO = 10  # Fehlversuche je Adresse und Konto
JE_ADRESSE = 50  # Fehlversuche je Adresse über alle Konten (hinter einem Proxy teilen sich u. U. viele eine Adresse)
_EINTRAEGE_MAX = 10_000

_sperre = threading.Lock()
_versuche: dict[tuple, list[float]] = {}


def _schluessel(adresse: str, konto: str) -> tuple[tuple[tuple, int], ...]:
    return ((adresse, konto.strip().lower()[:80]), JE_KONTO), ((adresse,), JE_ADRESSE)


def _gueltige(schluessel: tuple, jetzt: float) -> list[float]:
    return [t for t in _versuche.get(schluessel, ()) if jetzt - t < FENSTER]


def gesperrt(adresse: str, konto: str, jetzt: float | None = None) -> int:
    """Verbleibende Sperre in ganzen Minuten (aufgerundet), 0 = Anmeldung erlaubt."""
    jetzt = time.monotonic() if jetzt is None else jetzt
    rest = 0.0
    with _sperre:
        for schluessel, grenze in _schluessel(adresse, konto):
            zeiten = _gueltige(schluessel, jetzt)
            if len(zeiten) >= grenze:
                rest = max(rest, FENSTER - (jetzt - zeiten[-grenze]))
    return int(-(-rest // 60))


def fehlversuch(adresse: str, konto: str, jetzt: float | None = None) -> None:
    jetzt = time.monotonic() if jetzt is None else jetzt
    with _sperre:
        if len(_versuche) >= _EINTRAEGE_MAX:  # abgelaufene Einträge wegräumen, notfalls die ältesten
            for s in [s for s in _versuche if not _gueltige(s, jetzt)] or list(_versuche)[:_EINTRAEGE_MAX // 10]:
                del _versuche[s]
        for schluessel, _ in _schluessel(adresse, konto):
            _versuche[schluessel] = [*_gueltige(schluessel, jetzt), jetzt]


def erfolg(adresse: str, konto: str) -> None:
    """Richtig angemeldet: Fehlversuche für dieses Konto vergessen (die der Adresse insgesamt bleiben)."""
    with _sperre:
        _versuche.pop(_schluessel(adresse, konto)[0][0], None)


def zuruecksetzen() -> None:
    with _sperre:
        _versuche.clear()
