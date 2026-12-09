# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Sparpotenzial (eigener Menüpunkt): Maßnahmen mit Einsparpotenzial über alle CPO (ADR 0029,
services/sparpotenzial.py) mit Export als CSV/XLSX."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.routers.auswertungen import _auswertung, datei_antwort, tabelle, zeitraum_navigation
from app.services import seitencache, sparpotenzial
from app.services.auswertung import SPAR_MINDEST_KWH
from app.web import art_vorgabe, render

router = APIRouter(prefix="/sparpotenzial")


@router.get("")
@seitencache.gecacht
def seite(request: Request, art: str = Depends(art_vorgabe), jahr: str = "", nr: str = "", von: str = "", bis: str = "",
          ansicht: str = "", db: Session = Depends(get_db)):
    """`ansicht=regeln`: Regeln für alle je CPO statt der Maßnahmen je Person."""
    a = _auswertung(db, art, jahr, nr, von, bis)
    ansicht = "regeln" if ansicht == "regeln" else "massnahmen"
    return render(request, "sparpotenzial.html", {
        "a": a, "sp": sparpotenzial.berechnen(db, a), "ansicht": ansicht, "mindest": SPAR_MINDEST_KWH,
        **zeitraum_navigation(db, a.zeitraum, "/sparpotenzial", "ansicht=regeln" if ansicht == "regeln" else "")})


@router.get("/export/{name}.{format_}")
def export(name: str, format_: str, art: str = Depends(art_vorgabe), jahr: str = "", nr: str = "", von: str = "",
           bis: str = "", db: Session = Depends(get_db)):
    """`name`: massnahmen oder regeln."""
    tabellen = {"massnahmen": "sparpotenzial", "regeln": "sparregeln"}
    if name not in tabellen:
        raise HTTPException(404, "Unbekannte Tabelle")
    a = _auswertung(db, art, jahr, nr, von, bis)
    return datei_antwort(tabelle(a, tabellen[name], sp=sparpotenzial.berechnen(db, a)), format_)
