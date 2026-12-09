# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Übersicht und Bearbeitung aller Zuordnungsperioden."""
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import heute
from app.db import get_db
from app.formatierung import anzahl as anzahl_text, datum_lesen, wurde
from app.models import (FahrerOhneFahrzeug, Fahrzeug, FahrzeugOhneFahrer, Ladekarte, Ladevorgang,
                        ZuordnungFahrerFahrzeug, ZuordnungKarte)
from app.routers.ladekarten import ziel_lesen, ziele
from app.services import kennzahlen
from app.services import zeitleiste as zeitleiste_service
from app.services.aufloesung import neu_zuordnen_fahrer, neu_zuordnen_karte, zeitraum_vereinigen
from app.services.zuordnung import (ZuordnungsFehler, fahrer_fahrzeug_aendern, gueltig_am, ohne_dienstwagen_aendern,
                                    karten_zuordnung_aendern, ohne_fahrer_aendern)
from app.web import meldung, render, weiter

router = APIRouter(prefix="/stammdaten/zuordnungen")


@router.get("")
def uebersicht(request: Request, stichtag: str = "", db: Session = Depends(get_db)):
    fehler = None
    try:
        tag = datum_lesen(stichtag)
    except ValueError as e:
        tag, fehler = None, str(e)
    karten_q = select(ZuordnungKarte).join(Ladekarte).order_by(Ladekarte.kennung, ZuordnungKarte.gueltig_ab.desc())
    fahrer_q = select(ZuordnungFahrerFahrzeug).order_by(ZuordnungFahrerFahrzeug.gueltig_ab.desc())
    if tag:
        karten_q = karten_q.where(gueltig_am(ZuordnungKarte, tag))
        fahrer_q = fahrer_q.where(gueltig_am(ZuordnungFahrerFahrzeug, tag))
    return render(request, "stammdaten/zuordnungen.html", {
        "karten_zuordnungen": db.scalars(karten_q).all(), "fahrer_zuordnungen": db.scalars(fahrer_q).all(),
        "stichtag": tag, "fehler": fehler})


@router.get("/zeitleiste")
def zeitleiste(request: Request, jahr: str = "", ansicht: str = "jahr", status: str = "aktiv",
               nach: str = "fahrzeug", db: Session = Depends(get_db)):
    """Gantt-Ansicht der Zuordnungen; Standard: laufendes Kalenderjahr, Zeilen = Fahrzeuge.
    `ansicht`: jahr (blätterbar), 12monate, 5jahre, alles."""
    stichtag = heute()
    ansicht = ansicht if ansicht in ("12monate", "5jahre", "alles") else "jahr"
    rollierend = ansicht != "jahr"  # fester Zeitraum ohne Blättern
    gewaehlt = int(jahr) if jahr.isdigit() else stichtag.year
    von, bis = {"12monate": lambda: zeitleiste_service.bereich_rollierend(stichtag),
                "5jahre": lambda: zeitleiste_service.bereich_5jahre(stichtag),
                "alles": lambda: zeitleiste_service.bereich_alles(db, stichtag),
                "jahr": lambda: zeitleiste_service.bereich_jahr(gewaehlt)}[ansicht]()
    nach = nach if nach in zeitleiste_service.RICHTUNGEN else "fahrzeug"
    status = status if status in ("aktiv", "inaktiv", "alle") else "aktiv"
    zl = zeitleiste_service.berechnen(db, von, bis, stichtag, status=status, nach=nach)
    parameter = {"status": status, "nach": nach, **({"ansicht": ansicht} if rollierend else {"jahr": gewaehlt})}
    return render(request, "stammdaten/zeitleiste.html", {
        "zl": zl, "rollierend": rollierend, "ansicht": ansicht, "jahr": gewaehlt, "status": status, "nach": nach,
        "url": lambda **neu: "/stammdaten/zuordnungen/zeitleiste?" + urlencode(
            {k: v for k, v in {**parameter, **neu}.items() if v not in (None, "")})})


def _zurueck(request: Request, standard: str) -> str:
    """Nach dem Speichern zur aufrufenden Seite zurück (nur lokale Pfade)."""
    ziel = request.query_params.get("zurueck", "")
    return ziel if ziel.startswith("/") and not ziel.startswith("//") else standard


# ------------------------------------------------------------------ Ladekarte → Fahrer:in / Fahrzeug

def _karten_zuordnung(db: Session, zuordnung_id: int) -> ZuordnungKarte:
    z = db.get(ZuordnungKarte, zuordnung_id)
    if z is None:
        raise HTTPException(404, "Zuordnung nicht gefunden")
    return z


def _karten_formular(request, db, z, werte, fehler=None, status_code=200):
    # übrige Zeiträume derselben Karte: eine Karte hat zu jeder Zeit höchstens ein Ziel – Überschneidungen hier sichtbar
    weitere = db.scalars(select(ZuordnungKarte).where(ZuordnungKarte.ladekarte_id == z.ladekarte_id,
                                                      ZuordnungKarte.id != z.id)
                         .order_by(ZuordnungKarte.gueltig_ab.desc())).all()
    return render(request, "stammdaten/zuordnung_karte_formular.html",
                  {"z": z, "werte": werte, "fehler": fehler, "zurueck": _zurueck(request, "/stammdaten/zuordnungen"),
                   "weitere": weitere, **ziele(db, z.fahrer_id, z.fahrzeug_id),
                   # Knöpfe „Gültig ab/bis = erste/letzte Ladung“ der Karte
                   **dict(zip(("erster", "letzter"),
                              kennzahlen.erster_und_letzter(db, Ladevorgang.ladekarte_id == z.ladekarte_id)))},
                  status_code)


@router.get("/karte/{zuordnung_id}")
def karten_zuordnung_formular(request: Request, zuordnung_id: int, db: Session = Depends(get_db)):
    z = _karten_zuordnung(db, zuordnung_id)
    ziel = f"fahrer:{z.fahrer_id}" if z.fahrer_id else f"fahrzeug:{z.fahrzeug_id}"
    werte = {"ziel": ziel, "ab": z.gueltig_ab.isoformat(), "bis": z.gueltig_bis.isoformat() if z.gueltig_bis else "",
             "neu_zuordnen": "on"}  # Vorauswahl: beim Speichern neu zuordnen
    return _karten_formular(request, db, z, werte)


@router.post("/karte/{zuordnung_id}")
def karten_zuordnung_speichern(request: Request, zuordnung_id: int, ziel: str = Form(""), ab: str = Form(""),
                               bis: str = Form(""), neu_zuordnen: str | None = Form(None),
                               db: Session = Depends(get_db)):
    z = _karten_zuordnung(db, zuordnung_id)
    werte = {"ziel": ziel, "ab": ab, "bis": bis, "neu_zuordnen": neu_zuordnen}
    alt = (z.gueltig_ab, z.gueltig_bis)
    try:
        fahrer_id, fahrzeug_id = ziel_lesen(ziel)
        ab_datum = datum_lesen(ab)
        if ab_datum is None:
            raise ZuordnungsFehler("Bitte ein Beginndatum angeben.")
        hinweise = karten_zuordnung_aendern(db, z, ab=ab_datum, bis=datum_lesen(bis), fahrer_id=fahrer_id,
                                            fahrzeug_id=fahrzeug_id, heute=heute())
    except ValueError as e:
        db.rollback()
        return _karten_formular(request, db, z, werte, str(e), 422)
    if neu_zuordnen:
        n = neu_zuordnen_karte(db, z.ladekarte_id, *zeitraum_vereinigen(alt, (z.gueltig_ab, z.gueltig_bis)))
        neu_info = f"{anzahl_text(n, 'Ladevorgang')} (bereits importiert) {wurde(n)} neu zugeordnet."
    db.commit()
    meldung(request, "Zuordnung gespeichert.")
    if neu_zuordnen:
        meldung(request, neu_info)
    for h in hinweise:
        meldung(request, h, "warnung")
    return weiter(_zurueck(request, "/stammdaten/zuordnungen"))


@router.post("/karte/{zuordnung_id}/loeschen")
def karten_zuordnung_loeschen(request: Request, zuordnung_id: int, neu_zuordnen: str | None = Form(None),
                              db: Session = Depends(get_db)):
    z = _karten_zuordnung(db, zuordnung_id)
    karte_id, von, bis = z.ladekarte_id, z.gueltig_ab, z.gueltig_bis
    db.delete(z)
    if neu_zuordnen:
        n = neu_zuordnen_karte(db, karte_id, von, bis)
        meldung(request, f"{anzahl_text(n, 'Ladevorgang')} (bereits importiert) {wurde(n)} neu zugeordnet.")
    db.commit()
    meldung(request, "Zuordnung gelöscht.")
    return weiter(_zurueck(request, "/stammdaten/zuordnungen"))


# ------------------------------------------------------------------ Fahrer:in → Fahrzeug

def _fahrer_zuordnung(db: Session, zuordnung_id: int) -> ZuordnungFahrerFahrzeug:
    z = db.get(ZuordnungFahrerFahrzeug, zuordnung_id)
    if z is None:
        raise HTTPException(404, "Zuordnung nicht gefunden")
    return z


def _fahrer_formular(request, db, z, werte, fehler=None, status_code=200):
    fahrzeuge = db.scalars(select(Fahrzeug).where(Fahrzeug.aktiv | (Fahrzeug.id == z.fahrzeug_id))
                           .order_by(Fahrzeug.kennzeichen)).all()
    # übrige Fahrzeuge derselben Person: höchstens eines zu jeder Zeit – Überschneidungen hier sichtbar
    weitere = db.scalars(select(ZuordnungFahrerFahrzeug).where(ZuordnungFahrerFahrzeug.fahrer_id == z.fahrer_id,
                                                               ZuordnungFahrerFahrzeug.id != z.id)
                         .order_by(ZuordnungFahrerFahrzeug.gueltig_ab.desc())).all()
    return render(request, "stammdaten/zuordnung_fahrer_formular.html",
                  {"z": z, "werte": werte, "fehler": fehler, "fahrzeuge": fahrzeuge, "weitere": weitere,
                   "zurueck": _zurueck(request, "/stammdaten/zuordnungen")}, status_code)


@router.get("/fahrer/{zuordnung_id}")
def fahrer_zuordnung_formular(request: Request, zuordnung_id: int, db: Session = Depends(get_db)):
    z = _fahrer_zuordnung(db, zuordnung_id)
    werte = {"fahrzeug_id": str(z.fahrzeug_id), "ab": z.gueltig_ab.isoformat(),
             "bis": z.gueltig_bis.isoformat() if z.gueltig_bis else "", "neu_zuordnen": "on"}
    return _fahrer_formular(request, db, z, werte)


@router.post("/fahrer/{zuordnung_id}")
def fahrer_zuordnung_speichern(request: Request, zuordnung_id: int, fahrzeug_id: str = Form(""),
                               ab: str = Form(""), bis: str = Form(""), neu_zuordnen: str | None = Form(None),
                               db: Session = Depends(get_db)):
    z = _fahrer_zuordnung(db, zuordnung_id)
    werte = {"fahrzeug_id": fahrzeug_id, "ab": ab, "bis": bis, "neu_zuordnen": neu_zuordnen}
    alt = (z.gueltig_ab, z.gueltig_bis)
    try:
        if not fahrzeug_id.isdigit() or db.get(Fahrzeug, int(fahrzeug_id)) is None:
            raise ZuordnungsFehler("Bitte ein Fahrzeug wählen.")
        ab_datum = datum_lesen(ab)
        if ab_datum is None:
            raise ZuordnungsFehler("Bitte ein Beginndatum angeben.")
        hinweise = fahrer_fahrzeug_aendern(db, z, ab=ab_datum, bis=datum_lesen(bis), fahrzeug_id=int(fahrzeug_id),
                                           heute=heute())
    except ValueError as e:
        db.rollback()
        return _fahrer_formular(request, db, z, werte, str(e), 422)
    if neu_zuordnen:
        n = neu_zuordnen_fahrer(db, z.fahrer_id, *zeitraum_vereinigen(alt, (z.gueltig_ab, z.gueltig_bis)))
        neu_info = f"{anzahl_text(n, 'Ladevorgang')} (bereits importiert) {wurde(n)} neu zugeordnet."
    db.commit()
    meldung(request, "Zuordnung gespeichert.")
    if neu_zuordnen:
        meldung(request, neu_info)
    for h in hinweise:
        meldung(request, h, "warnung")
    return weiter(_zurueck(request, "/stammdaten/zuordnungen"))


@router.post("/fahrer/{zuordnung_id}/loeschen")
def fahrer_zuordnung_loeschen(request: Request, zuordnung_id: int, neu_zuordnen: str | None = Form(None),
                              db: Session = Depends(get_db)):
    z = _fahrer_zuordnung(db, zuordnung_id)
    fahrer_id, von, bis = z.fahrer_id, z.gueltig_ab, z.gueltig_bis
    db.delete(z)
    if neu_zuordnen:
        n = neu_zuordnen_fahrer(db, fahrer_id, von, bis)
        meldung(request, f"{anzahl_text(n, 'Ladevorgang')} (bereits importiert) {wurde(n)} neu zugeordnet.")
    db.commit()
    meldung(request, "Zuordnung gelöscht.")
    return weiter(_zurueck(request, "/stammdaten/zuordnungen"))


# ------------------------------------------------------------------ Fahrzeug ohne Fahrer:in

def _ohne(db: Session, ohne_id: int) -> FahrzeugOhneFahrer:
    o = db.get(FahrzeugOhneFahrer, ohne_id)
    if o is None:
        raise HTTPException(404, "Zeitraum nicht gefunden")
    return o


def _ohne_formular(request, o, werte, fehler=None, status_code=200):
    return render(request, "stammdaten/zuordnung_ohne_formular.html",
                  {"o": o, "werte": werte, "fehler": fehler,
                   "zurueck": _zurueck(request, f"/stammdaten/fahrzeuge/{o.fahrzeug_id}")}, status_code)


@router.get("/ohne/{ohne_id}")
def ohne_formular(request: Request, ohne_id: int, db: Session = Depends(get_db)):
    o = _ohne(db, ohne_id)
    return _ohne_formular(request, o, {"ab": o.gueltig_ab.isoformat(),
                                       "bis": o.gueltig_bis.isoformat() if o.gueltig_bis else ""})


@router.post("/ohne/{ohne_id}")
def ohne_speichern(request: Request, ohne_id: int, ab: str = Form(""), bis: str = Form(""),
                   db: Session = Depends(get_db)):
    o = _ohne(db, ohne_id)
    try:
        ab_datum = datum_lesen(ab)
        if ab_datum is None:
            raise ZuordnungsFehler("Bitte ein Beginndatum angeben.")
        hinweise = ohne_fahrer_aendern(db, o, ab=ab_datum, bis=datum_lesen(bis))
    except ValueError as e:
        db.rollback()
        return _ohne_formular(request, o, {"ab": ab, "bis": bis}, str(e), 422)
    db.commit()
    meldung(request, "Zeitraum „ohne Fahrer:in“ gespeichert.")
    for h in hinweise:
        meldung(request, h)
    return weiter(_zurueck(request, f"/stammdaten/fahrzeuge/{o.fahrzeug_id}"))


@router.post("/ohne/{ohne_id}/loeschen")
def ohne_loeschen(request: Request, ohne_id: int, db: Session = Depends(get_db)):
    o = _ohne(db, ohne_id)
    fahrzeug_id = o.fahrzeug_id
    db.delete(o)
    db.commit()
    meldung(request, "Zeitraum „ohne Fahrer:in“ gelöscht – der Zeitraum gilt wieder als Lücke, falls niemand zugeordnet ist.")
    return weiter(_zurueck(request, f"/stammdaten/fahrzeuge/{fahrzeug_id}"))


# ------------------------------------------------------------------ Fahrer:in ohne Dienstwagen

def _ohne_dw(db: Session, ohne_id: int) -> FahrerOhneFahrzeug:
    o = db.get(FahrerOhneFahrzeug, ohne_id)
    if o is None:
        raise HTTPException(404, "Zeitraum nicht gefunden")
    return o


def _ohne_dw_formular(request, o, werte, fehler=None, status_code=200):
    return render(request, "stammdaten/zuordnung_ohne_dienstwagen_formular.html",
                  {"o": o, "werte": werte, "fehler": fehler,
                   "zurueck": _zurueck(request, f"/stammdaten/fahrer/{o.fahrer_id}#fahrzeug")}, status_code)


@router.get("/ohne-dienstwagen/{ohne_id}")
def ohne_dienstwagen_formular(request: Request, ohne_id: int, db: Session = Depends(get_db)):
    o = _ohne_dw(db, ohne_id)
    return _ohne_dw_formular(request, o, {"ab": o.gueltig_ab.isoformat(), "grund": o.grund or "",
                                          "bis": o.gueltig_bis.isoformat() if o.gueltig_bis else ""})


@router.post("/ohne-dienstwagen/{ohne_id}")
def ohne_dienstwagen_speichern(request: Request, ohne_id: int, ab: str = Form(""), bis: str = Form(""),
                               grund: str = Form(""), db: Session = Depends(get_db)):
    o = _ohne_dw(db, ohne_id)
    try:
        ab_datum = datum_lesen(ab)
        if ab_datum is None:
            raise ZuordnungsFehler("Bitte ein Beginndatum angeben.")
        hinweise = ohne_dienstwagen_aendern(db, o, ab=ab_datum, bis=datum_lesen(bis), grund=grund)
    except ValueError as e:
        db.rollback()
        return _ohne_dw_formular(request, o, {"ab": ab, "bis": bis, "grund": grund}, str(e), 422)
    db.commit()
    meldung(request, "Zeitraum „ohne Dienstwagen“ gespeichert.")
    for h in hinweise:
        meldung(request, h)
    return weiter(_zurueck(request, f"/stammdaten/fahrer/{o.fahrer_id}#fahrzeug"))


@router.post("/ohne-dienstwagen/{ohne_id}/loeschen")
def ohne_dienstwagen_loeschen(request: Request, ohne_id: int, db: Session = Depends(get_db)):
    o = _ohne_dw(db, ohne_id)
    fahrer_id = o.fahrer_id
    db.delete(o)
    db.commit()
    meldung(request, "Zeitraum „ohne Dienstwagen“ gelöscht – Ladungen ohne Fahrzeug in dieser Zeit sind wieder Aufgaben.")
    return weiter(_zurueck(request, f"/stammdaten/fahrer/{fahrer_id}#fahrzeug"))
