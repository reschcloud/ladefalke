# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Pauschalen: Wallboxen mit monatlichem Fixbetrag (z. B. eSolution Home), manuell erfasst, Beträge netto.

Optional mit PDF-Rechnung (auch nachträglich, ersetzbar, entfernbar): wird nur abgelegt wie die Import-Dateien,
nicht gelesen; Anzeige unter /import/pauschalen/{id}/datei.

Teil der Import-Seite: die Übersicht steht dort im Abschnitt „Pauschalen“ (`uebersicht`), Anlegen und Bearbeiten
unter /import/pauschalen/…; die frühere Adresse /pauschalen leitet dorthin um.
"""
import mimetypes
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from sqlalchemy import extract, select
from sqlalchemy.orm import Session

from app.config import heute
from app.db import get_db
from app.formatierung import decimal_lesen, monat_lesen, zahl
from app.models import Ladeart, Pauschale
from app.services.importe import datei_ablegen, datei_frei, upload_verzeichnis
from app.web import meldung, render, weiter

DATEI_MAX = 20 * 1024 * 1024  # Bytes – Rechnungs-PDFs sind weit kleiner

router = APIRouter(prefix="/import/pauschalen")
alt = APIRouter()  # frühere Adresse (Lesezeichen)


def ziel(jahr: int | None = None) -> str:
    """Abschnitt „Pauschalen“ auf der Import-Seite (aufgeklappt), für ein Jahr – ohne Angabe das laufende."""
    return f"/import?pauschalen_jahr={jahr or heute().year}#pauschalen"


def _laden(db: Session, pauschale_id: int) -> Pauschale:
    p = db.get(Pauschale, pauschale_id)
    if p is None:
        raise HTTPException(404, "Pauschale nicht gefunden")
    return p


def _pruefen(db: Session, werte: dict, pauschale_id: int | None) -> tuple[dict, dict]:
    """Liefert (Fehler, Daten zum Speichern)."""
    fehler, daten = {}, {"bezeichnung": werte["bezeichnung"].strip(), "notiz": werte["notiz"].strip() or None}
    try:
        daten["monat"] = monat_lesen(werte["monat"])
        if daten["monat"] is None:
            fehler["monat"] = "Bitte einen Monat angeben."
    except ValueError as e:
        fehler["monat"] = str(e)
    anzahl = werte["anzahl"].strip()
    if not anzahl:
        daten["anzahl"] = None
    elif anzahl.isdigit():
        daten["anzahl"] = int(anzahl)
    else:
        fehler["anzahl"] = "Bitte eine ganze Zahl (0 oder mehr) angeben oder leer lassen."
    if not daten["bezeichnung"]:
        fehler["bezeichnung"] = "Bitte eine Bezeichnung angeben (z. B. Wallbox-Standort)."
    for feld, stellen, name in (("kwh", "0.001", "kWh"), ("betrag_netto", "0.01", "Betrag")):
        try:
            wert = decimal_lesen(werte[feld])
        except ValueError as e:
            fehler[feld] = str(e)
            continue
        if wert is None or wert < 0:
            fehler[feld] = f"Bitte {name} angeben (0 oder mehr)."
        else:
            daten[feld] = wert.quantize(Decimal(stellen))
    if werte["ladeart"] not in Ladeart.__members__:
        fehler["ladeart"] = "Bitte eine Ladeart wählen."
    else:
        daten["ladeart"] = Ladeart(werte["ladeart"])
    if "monat" not in fehler and "bezeichnung" not in fehler and db.scalar(select(Pauschale.id).where(
            Pauschale.monat == daten["monat"], Pauschale.bezeichnung == daten["bezeichnung"],
            Pauschale.id != (pauschale_id or 0))):
        fehler["bezeichnung"] = "Für diesen Monat gibt es bereits eine Pauschale mit dieser Bezeichnung."
    return fehler, daten


async def _pdf_lesen(datei: UploadFile | None, fehler: dict) -> tuple[str, bytes] | None:
    """Hochgeladene PDF (Name, Inhalt) oder None, wenn keine gewählt; ungültige Dateien als Fehler."""
    if datei is None or not datei.filename:
        return None
    inhalt = await datei.read(DATEI_MAX + 1)
    if len(inhalt) > DATEI_MAX:
        fehler["datei"] = "Die Datei ist zu groß (höchstens 20 MB)."
    elif not inhalt.startswith(b"%PDF-"):
        fehler["datei"] = "Bitte eine PDF-Datei wählen."
    else:
        return Path(datei.filename).name[:300], inhalt
    return None


def _datei_uebernehmen(db: Session, p: Pauschale, pdf: tuple[str, bytes] | None, entfernen: bool) -> Path | None:
    """Neue PDF ablegen bzw. bisherige entfernen; liefert die nicht mehr verwendete Datei (nach dem Commit löschen)."""
    alt = p.datei_pfad
    if pdf is not None:
        p.datei_pfad, _ = datei_ablegen("rechnung.pdf", pdf[1])
        p.datei_name = pdf[0] if pdf[0].lower().endswith(".pdf") else pdf[0] + ".pdf"
    elif entfernen:
        p.datei_pfad = p.datei_name = None
    if alt is None or alt == p.datei_pfad:
        return None
    db.flush()
    return datei_frei(db, alt)


def _formular(request, p, werte, fehler=None, status_code=200, bezeichnungen=()):
    return render(request, "pauschalen/formular.html", {
        "p": p, "werte": werte, "fehler": fehler or {}, "bezeichnungen": bezeichnungen,
        "ladearten": [(a.value, a.label) for a in Ladeart]}, status_code)


def _bisherige_bezeichnungen(db: Session) -> list[str]:
    return list(db.scalars(select(Pauschale.bezeichnung).distinct().order_by(Pauschale.bezeichnung)))


def uebersicht(db: Session, jahr: str = "") -> dict:
    """Daten für den Abschnitt „Pauschalen“ der Import-Seite: Pauschalen des gewählten Jahres mit Summen."""
    jahre = sorted({int(j) for j in db.scalars(select(extract("year", Pauschale.monat)).distinct())}
                   | {heute().year}, reverse=True)
    gewaehlt = int(jahr) if jahr.isdigit() else jahre[0]
    pauschalen = db.scalars(select(Pauschale).where(extract("year", Pauschale.monat) == gewaehlt)
                            .order_by(Pauschale.monat.desc(), Pauschale.bezeichnung)).all()
    return {"pauschalen": pauschalen, "pauschalen_jahre": jahre, "pauschalen_jahr": gewaehlt,
            "pauschalen_offen": bool(jahr),  # eingeklappt, außer ein Jahr wurde gezielt aufgerufen
            "pauschalen_anzahl": sum(p.anzahl or 0 for p in pauschalen),
            "pauschalen_anzahl_fehlt": any(p.anzahl is None for p in pauschalen),
            "pauschalen_kwh": sum((p.kwh for p in pauschalen), Decimal(0)),
            "pauschalen_betrag": sum((p.betrag_netto for p in pauschalen), Decimal(0))}


@alt.get("/pauschalen")
def frueher(jahr: str = ""):
    return RedirectResponse(ziel(int(jahr) if jahr.isdigit() else None), status_code=301)


@router.get("/neu")
def neu_formular(request: Request, db: Session = Depends(get_db)):
    werte = {"monat": heute().strftime("%Y-%m"), "ladeart": "privat"}
    return _formular(request, None, werte, bezeichnungen=_bisherige_bezeichnungen(db))


@router.post("/neu")
async def neu(request: Request, monat: str = Form(""), bezeichnung: str = Form(""), kwh: str = Form(""),
              betrag_netto: str = Form(""), anzahl: str = Form(""), ladeart: str = Form("privat"),
              notiz: str = Form(""), datei: UploadFile | None = File(None), db: Session = Depends(get_db)):
    werte = {"monat": monat, "bezeichnung": bezeichnung, "kwh": kwh, "betrag_netto": betrag_netto,
             "anzahl": anzahl, "ladeart": ladeart, "notiz": notiz}
    fehler, daten = _pruefen(db, werte, None)
    pdf = await _pdf_lesen(datei, fehler)
    if fehler:
        return _formular(request, None, werte, _datei_hinweis(fehler, pdf), 422, _bisherige_bezeichnungen(db))
    p = Pauschale(**daten)
    db.add(p)
    _datei_uebernehmen(db, p, pdf, False)
    db.commit()
    meldung(request, f"Pauschale „{p.bezeichnung}“ für {p.monat:%m/%Y} angelegt.")
    return weiter(ziel(p.monat.year))


def _datei_hinweis(fehler: dict, pdf: tuple[str, bytes] | None) -> dict:
    """Eine gültige PDF kann der Browser nach einem Fehler nicht erneut mitschicken – darauf hinweisen."""
    if pdf is not None and "datei" not in fehler:
        fehler["datei"] = f"„{pdf[0]}“ bitte erneut auswählen (wegen der anderen Fehler nicht gespeichert)."
    return fehler


@router.get("/{pauschale_id}/datei")
def datei_anzeigen(pauschale_id: int, db: Session = Depends(get_db)):
    """PDF-Rechnung der Pauschale im Browser öffnen."""
    p = _laden(db, pauschale_id)
    pfad = upload_verzeichnis() / p.datei_pfad if p.datei_pfad else None
    if pfad is None or not pfad.exists():
        raise HTTPException(404, "Keine Rechnung hinterlegt")
    return FileResponse(pfad, filename=p.datei_name or "rechnung.pdf",
                        media_type=mimetypes.guess_type(p.datei_name or "x.pdf")[0] or "application/pdf",
                        content_disposition_type="inline")


@router.get("/{pauschale_id}/vorschaubild")
def vorschaubild(pauschale_id: int, db: Session = Depends(get_db)):
    """Erste Seite der PDF-Rechnung als JPG (Miniatur im Formular, wie in der Import-Vorschau)."""
    from app.services.reports import als_jpg
    p = _laden(db, pauschale_id)
    pfad = upload_verzeichnis() / p.datei_pfad if p.datei_pfad else None
    if pfad is None or not pfad.exists():
        raise HTTPException(404, "Keine Rechnung hinterlegt")
    try:
        bild = als_jpg(pfad.read_bytes(), 1, breite_px=900)
    except HTTPException:
        raise
    except Exception:  # beschädigte oder verschlüsselte PDF: dann eben ohne Miniatur
        raise HTTPException(404, "PDF nicht lesbar")
    # Inhalt hängt an der Datei – die Adresse aber an der Pauschale (PDF ersetzbar), daher nur kurz zwischenspeichern
    return Response(bild, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})


@router.get("/{pauschale_id}")
def bearbeiten_formular(request: Request, pauschale_id: int, db: Session = Depends(get_db)):
    p = _laden(db, pauschale_id)
    werte = {"monat": p.monat.strftime("%Y-%m"), "bezeichnung": p.bezeichnung, "kwh": zahl(p.kwh, 3),
             "betrag_netto": zahl(p.betrag_netto, 2), "anzahl": "" if p.anzahl is None else str(p.anzahl),
             "ladeart": p.ladeart.value, "notiz": p.notiz}
    return _formular(request, p, werte, bezeichnungen=_bisherige_bezeichnungen(db))


@router.post("/{pauschale_id}")
async def bearbeiten(request: Request, pauschale_id: int, monat: str = Form(""), bezeichnung: str = Form(""),
                     kwh: str = Form(""), betrag_netto: str = Form(""), anzahl: str = Form(""),
                     ladeart: str = Form("privat"), notiz: str = Form(""), datei: UploadFile | None = File(None),
                     datei_entfernen: str = Form(""), db: Session = Depends(get_db)):
    p = _laden(db, pauschale_id)
    werte = {"monat": monat, "bezeichnung": bezeichnung, "kwh": kwh, "betrag_netto": betrag_netto,
             "anzahl": anzahl, "ladeart": ladeart, "notiz": notiz}
    fehler, daten = _pruefen(db, werte, p.id)
    pdf = await _pdf_lesen(datei, fehler)
    if fehler:
        return _formular(request, p, werte, _datei_hinweis(fehler, pdf), 422, _bisherige_bezeichnungen(db))
    for feld, wert in daten.items():
        setattr(p, feld, wert)
    frei = _datei_uebernehmen(db, p, pdf, bool(datei_entfernen))
    db.commit()
    if frei is not None:
        frei.unlink(missing_ok=True)
    meldung(request, f"Pauschale „{p.bezeichnung}“ für {p.monat:%m/%Y} gespeichert.")
    return weiter(ziel(p.monat.year))


@router.post("/{pauschale_id}/loeschen")
def loeschen(request: Request, pauschale_id: int, db: Session = Depends(get_db)):
    p = _laden(db, pauschale_id)
    jahr, pfad = p.monat.year, p.datei_pfad
    db.delete(p)
    db.flush()
    frei = datei_frei(db, pfad)
    db.commit()
    if frei is not None:
        frei.unlink(missing_ok=True)
    meldung(request, f"Pauschale „{p.bezeichnung}“ für {p.monat:%m/%Y} gelöscht.")
    return weiter(ziel(jahr))
