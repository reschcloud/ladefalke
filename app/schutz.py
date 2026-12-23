# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Schutz an der HTTP-Schnittstelle (ADR 0035): Antwort-Header (CSP, nosniff), Größengrenze für Anfragen und sichere
Auslieferung hochgeladener Dateien."""
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from starlette.datastructures import FormData

DATEI_MAX = 20 * 1024 * 1024  # Bytes je hochgeladener Datei – Rechnungen sind weit kleiner
ANFRAGE_MAX = 25 * 1024 * 1024  # ganze Anfrage (eine Datei samt Formular)
ANFRAGE_MAX_IMPORT = 1024 * 1024 * 1024  # POST /import: viele Dateien auf einmal
ANFRAGE_MAX_ANONYM = 64 * 1024  # ohne Anmeldung gibt es nur kleine Formulare

# Der Browser lädt nichts von Dritten (ADR 0022). „unsafe-inline“: Die Vorlagen enthalten eigene Skripte und Stile.
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")


def kopfzeilen_setzen(antwort) -> None:
    """Sicherheits-Header für jede Antwort. PDF ohne CSP: „object-src“ hält sonst den PDF-Betrachter mancher Browser
    auf – ein PDF führt kein Skript mit der Sitzung der App aus."""
    antwort.headers.setdefault("X-Content-Type-Options", "nosniff")
    antwort.headers.setdefault("Referrer-Policy", "same-origin")
    antwort.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if not antwort.headers.get("content-type", "").startswith("application/pdf"):
        antwort.headers.setdefault("Content-Security-Policy", CSP)


class AnfrageGrenze:
    """ASGI-Middleware (innerhalb der Sitzung): weist zu große Anfragen ab, bevor sie eingelesen sind – ohne
    Anmeldung schon ab ANFRAGE_MAX_ANONYM (FastAPI liest Formulare vor der Anmeldeprüfung)."""

    def __init__(self, app):
        self.app = app

    @staticmethod
    def grenze(scope) -> int:
        if not scope.get("session", {}).get("benutzer_id"):
            return ANFRAGE_MAX_ANONYM
        return ANFRAGE_MAX_IMPORT if scope["path"] == "/import" else ANFRAGE_MAX

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        grenze, gelesen = self.grenze(scope), 0
        laenge = dict(scope["headers"]).get(b"content-length", b"")
        if laenge.isdigit() and int(laenge) > grenze:
            antwort = (RedirectResponse("/login", 303) if grenze == ANFRAGE_MAX_ANONYM  # meist: Sitzung abgelaufen
                       else PlainTextResponse("Die Anfrage ist zu groß.", 413))
            return await antwort(scope, receive, send)

        async def begrenzt():  # ohne (oder mit falscher) Längenangabe: beim Lesen mitzählen
            nonlocal gelesen
            nachricht = await receive()
            gelesen += len(nachricht.get("body", b""))
            if gelesen > grenze:
                raise HTTPException(413, "Die Anfrage ist zu groß.")
            return nachricht
        await self.app(scope, begrenzt, send)


async def formular_lesen(request: Request) -> FormData:
    """Abhängigkeit für Routen mit frei benannten Feldern: Nur das Einlesen läuft im Event-Loop, die Route selbst
    (`def`) im Threadpool – Datenbank, PDF und Mail halten sonst die ganze App an."""
    return await request.form(max_files=2000)


def datei_lesen(datei) -> bytes:
    """Inhalt einer hochgeladenen Datei (leer, wenn keine gewählt); höchstens DATEI_MAX + 1 Bytes."""
    return datei.file.read(DATEI_MAX + 1) if hasattr(datei, "file") else b""


def zu_gross(inhalt: bytes) -> str | None:
    return f"Die Datei ist zu groß (höchstens {DATEI_MAX // 1024 // 1024} MB)." if len(inhalt) > DATEI_MAX else None


def ist_text(inhalt: bytes) -> bool:
    return b"\0" not in inhalt[:4096]


def datei_antwort(pfad: Path, dateiname: str, anzeigen: bool) -> FileResponse:
    """Hochgeladene Datei ausliefern. Der Typ kommt aus Inhalt und Endung, nie ungeprüft aus dem Dateinamen: PDF und
    CSV (als reiner Text) lassen sich im Browser anzeigen, alles andere nur herunterladen."""
    with open(pfad, "rb") as f:
        anfang = f.read(4096)
    if anfang.startswith(b"%PDF-"):
        typ = "application/pdf"
    elif dateiname.lower().endswith(".csv") and ist_text(anfang):
        typ = "text/plain" if anzeigen else "text/csv"
    else:
        typ, anzeigen = "application/octet-stream", False
    return FileResponse(pfad, filename=dateiname, media_type=typ,
                        content_disposition_type="inline" if anzeigen else "attachment")
