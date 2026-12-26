# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Einstellungen: Stichtag, Topliste, Plausibilität, Vorgaben der kWh-Schätzung, Strompreis-Vorbelegung, Reports,
E-Mail, Protokoll und Syslog, Backup."""
import re
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app import auth, schutz
from app.db import get_db
from app.formatierung import anzahl as anzahl_text, datum, datum_lesen, decimal_lesen, email_lesen, zahl
from app.config import einstellungen as konfiguration
from sqlalchemy import func, select

from app.models import CpoStromart, Ladevorgang, RichtlinieFassung, RichtlinieKenntnisnahme, Spritpreis, Steuersatz
from app.services import nachweise, protokoll, stromart
from app.services import aktualisierung, app_einstellungen, benutzer as benutzer_dienst, backup, einstellungen_pruefen, geodaten, hostinfo, kosten, mail, oil_bulletin, syslog
from app.services.evse import LAENDER
from app.services.einstellungen_pruefen import FEATURES, GANZZAHLEN
from app.services.app_einstellungen import AUFGABEN_INTERVALLE, BACKUP_ZEITPLAENE, STANDARD, TLP, WOCHENTAGE
from app.web import meldung, render, weiter

router = APIRouter(prefix="/einstellungen")


def _anzeige(e: app_einstellungen.AppEinstellungen) -> dict:
    """Einstellungen als Formularwerte (deutsche Zahlen)."""
    return {
        "topliste_m": zahl(e.topliste_m, 1) if e.topliste_m is not None else "",
        "topliste_mindestmenge": zahl(e.topliste_mindestmenge, 1),
        "firmenland": e.firmenland, "vorsteuer_prozent": zahl(e.vorsteuer_prozent, 0 if e.vorsteuer_prozent % 1 == 0 else 2), "sprit_art": e.sprit_art,
        "ust_nachgetragen": datum(date.fromisoformat(e.ust_nachgetragen)) if e.ust_nachgetragen else "",
        "co2e_strom": zahl(e.co2e_strom, 0) if e.co2e_strom is not None else "",
        "co2e_verbrauch_e": zahl(e.co2e_verbrauch_e, 1), "co2e_verbrauch_verbrenner": zahl(e.co2e_verbrauch_verbrenner, 1),
        "co2e_verbrenner": zahl(e.co2e_verbrenner, 2),
        "plausibel_ac_max_kw": zahl(e.plausibel_ac_max_kw, 1), "plausibel_dc_min_kw": zahl(e.plausibel_dc_min_kw, 1),
        "plausibel_dc_max_kw": zahl(e.plausibel_dc_max_kw, 0),
        "schaetzung_ac_kw": zahl(e.schaetzung_ac_kw, 1), "schaetzung_dc_kw": zahl(e.schaetzung_dc_kw, 1),
        "schaetzung_obergrenze_kwh": zahl(e.schaetzung_obergrenze_kwh, 1),
        "versand_pausiert": e.versand_pausiert,
        **{feld: str(getattr(e, feld)) for feld in GANZZAHLEN},
        **{feld: getattr(e, feld) for feld in FEATURES},
        "backup_zeitplan": e.backup_zeitplan, "backup_wochentag": str(e.backup_wochentag), "backup_uhrzeit": e.backup_uhrzeit,
        "mail_server": e.mail_server, "mail_port": str(e.mail_port), "mail_verbindung": e.mail_verbindung,
        "mail_benutzer": e.mail_benutzer, "mail_absender": e.mail_absender, "mail_absender_name": e.mail_absender_name,
        "mail_antwort_an": e.mail_antwort_an,  # das Passwort nie ausgeben
        "report_tlp": e.report_tlp, "report_auto": e.report_auto, "report_auto_tag": str(e.report_auto_tag),
        "report_auto_uhrzeit": e.report_auto_uhrzeit, "report_auto_fahrer": e.report_auto_fahrer,
        "report_auto_zusammenfassung": e.report_auto_zusammenfassung, "report_auto_laengere": e.report_auto_laengere,
        "report_auto_karten_cpo": e.report_auto_karten_cpo, "report_auto_flottenbilanz": e.report_auto_flottenbilanz,
        "zuordnungen_auto_an": e.zuordnungen_auto_an, "zuordnungen_auto": e.zuordnungen_auto_intervall,
        "zuordnungen_auto_wochentag": str(e.zuordnungen_auto_wochentag),
        "zuordnungen_auto_tag": str(e.zuordnungen_auto_tag), "zuordnungen_auto_uhrzeit": e.zuordnungen_auto_uhrzeit,
        "aufgaben_auto_an": e.aufgaben_auto_an, "aufgaben_auto": e.aufgaben_auto_intervall,
        "aufgaben_auto_wochentag": str(e.aufgaben_auto_wochentag),
        "aufgaben_auto_tag": str(e.aufgaben_auto_tag), "aufgaben_auto_uhrzeit": e.aufgaben_auto_uhrzeit,
        "aufgaben_auto_nur_offen": e.aufgaben_auto_nur_offen,
        "syslog_server": e.syslog_server, "syslog_port": str(e.syslog_port), "syslog_protokoll": e.syslog_protokoll,
        "syslog_format": e.syslog_format, "syslog_facility": e.syslog_facility, "syslog_hostname": e.syslog_hostname,
        "syslog_aenderungen": e.syslog_aenderungen, "syslog_app": e.syslog_app, "syslog_werte": e.syslog_werte}


def _formular(request: Request, werte: dict, fehler: dict | None = None, status_code: int = 200,
              db: Session | None = None):
    return render(request, "einstellungen.html", {"werte": werte, "fehler": fehler or {},
                                                  "standard": _anzeige(app_einstellungen.aus_werten(STANDARD)),
                                                  "laender": sorted(LAENDER.items(), key=lambda e: e[1]),
                                                  "laender_namen": LAENDER,
                                                  "spritpreise": db.scalars(select(Spritpreis).order_by(
                                                      Spritpreis.gueltig_ab.desc())).all() if db else [],
                                                  "oil_bulletin": {"status": oil_bulletin.status(db) if db else {},
                                                                   "arten": oil_bulletin.ARTEN, "seite": oil_bulletin.SEITE},
                                                  "system": {"geodaten": geodaten.status(db) if db else {},
                                                             "release": aktualisierung.status(db) if db else {},
                                                             "laufende": aktualisierung.laufende(),
                                                             "verfuegbar": aktualisierung.verfuegbar(),
                                                             "release_seite": aktualisierung.release_seite(aktualisierung.verfuegbar()),
                                                             "host": hostinfo.info(), "grenze": hostinfo.GRENZE,
                                                             "env_admin": db is not None and benutzer_dienst.env_admin_ueberfluessig(db)},
                                                  "steuersaetze": db.scalars(select(Steuersatz).order_by(
                                                      Steuersatz.land, Steuersatz.gueltig_ab)).all() if db else [],
                                                  "cpo_liste": _cpo_liste(db) if db else {},
                                                  "richtlinie": _richtlinie(db) if db else {"fassungen": []},
                                                  "backup": {"liste": backup.liste(), "status": backup.status(),
                                                             "passwort": bool(konfiguration().backup_passwort),
                                                             "zeitplaene": BACKUP_ZEITPLAENE, "wochentage": WOCHENTAGE},
                                                  "tlp": TLP, "aufgaben_intervalle": AUFGABEN_INTERVALLE,
                                                  "monatstage": app_einstellungen.MONATSTAGE,
                                                  "syslog": {"protokolle": syslog.PROTOKOLLE, "formate": syslog.FORMATE,
                                                             "facilities": list(syslog.FACILITIES),
                                                             "status": syslog.status(),
                                                             "rechnername": syslog._hostname(),
                                                             "ca": bool(db and app_einstellungen.laden(db).syslog_ca)},
                                                  "mail": {"verbindungen": mail.VERBINDUNGEN,
                                                           "konfig": mail.konfiguration(db) if db is not None else None,
                                                           "an": request.state.benutzer.email or ""}},
                  status_code)


@router.get("")
def anzeigen(request: Request, db: Session = Depends(get_db)):
    return _formular(request, _anzeige(app_einstellungen.laden(db)), db=db)


@router.post("", dependencies=[Depends(auth.admin_erforderlich)])  # lesen dürfen alle, ändern nur Admins
def speichern(request: Request, formular: FormData = Depends(schutz.formular_lesen), db: Session = Depends(get_db)):
    werte = einstellungen_pruefen.lesen(formular)
    daten, fehler = einstellungen_pruefen.pruefen(werte, formular)
    if fehler:
        return _formular(request, werte, fehler, 422, db=db)
    alt = app_einstellungen.laden(db)
    app_einstellungen.speichern(db, daten)
    if (alt.firmenland, alt.vorsteuer_prozent) != (daten["firmenland"], Decimal(daten["vorsteuer_prozent"])):
        kosten.neu_berechnen(db)  # tatsächliche Kosten hängen von Land und Vorsteuerabzug ab
    text = "Einstellungen gespeichert."
    if (alt.plausibel_ac_max_kw, alt.plausibel_dc_min_kw) != (Decimal(daten["plausibel_ac_max_kw"]),
                                                              Decimal(daten["plausibel_dc_min_kw"])):
        db.flush()  # AC/DC aus der Ø-Leistung hängt an diesen Grenzen
        if n := _stromart_neu(db):
            text += f" AC/DC von {anzahl_text(n, 'Ladevorgang', dativ=True)} neu bestimmt."
    db.commit()
    syslog.laden(db)
    meldung(request, text)
    # zurück zur zuletzt bearbeiteten Gruppe (Anker aus dem Formular, nur Kleinbuchstaben)
    gruppe = str(formular.get("gruppe") or "")
    return weiter("/einstellungen" + (f"#{gruppe}" if re.fullmatch(r"[a-z]{1,30}", gruppe) else ""))



# ------------------------------------------------------------------ System: Geodaten und Updates (nur Admin)

@router.post("/geodaten/laden", dependencies=[Depends(auth.admin_erforderlich)])
def geodaten_laden(request: Request):
    """Postleitzahlen jetzt neu laden (im Hintergrund, dauert etwa eine Minute)."""
    if geodaten.status_laeuft():
        meldung(request, "Die Geodaten werden bereits geladen.", "warnung")
    else:
        geodaten.im_hintergrund()
        meldung(request, "Die Geodaten werden im Hintergrund geladen – das dauert etwa eine Minute. Danach sind alle "
                         "Ladeorte neu verortet.")
    return weiter("/einstellungen#system")


@router.post("/update/pruefen", dependencies=[Depends(auth.admin_erforderlich)])
def update_pruefen_jetzt(request: Request, db: Session = Depends(get_db)):
    """Jetzt nach einem neuen Release sehen."""
    neu = aktualisierung.pruefen(db)
    st = aktualisierung.status(db)
    if not st.get("ok"):
        meldung(request, f"Abfrage fehlgeschlagen ({st.get('fehler')}).", "fehler")
    elif neu:
        meldung(request, f"Version {neu} ist verfügbar.")
    else:
        meldung(request, "Die App ist auf dem neuesten Stand.")
    return weiter("/einstellungen#system")


# ------------------------------------------------------------------ Spritpreise (nur Admin)

@router.post("/versand-fortsetzen", dependencies=[Depends(auth.admin_erforderlich)])
def versand_fortsetzen(request: Request, db: Session = Depends(get_db)):
    """Automatischen Versand nach dem Einspielen einer Sicherung wieder aufnehmen (services/versand.py)."""
    app_einstellungen.speichern(db, {"versand_pausiert": ""})
    db.commit()
    meldung(request, "Automatischer Versand läuft wieder.")
    return weiter("/einstellungen#reports")


@router.post("/oil-bulletin/laden", dependencies=[Depends(auth.admin_erforderlich)])
def oil_bulletin_laden(request: Request, db: Session = Depends(get_db)):
    """Spritpreise jetzt aus dem EU Weekly Oil Bulletin laden (Download)."""
    try:
        ergebnis = oil_bulletin.laden_und_uebernehmen(db, "download")
        meldung(request, f"Spritpreise aus dem Oil Bulletin: {ergebnis.text}")
    except Exception as e:  # noqa: BLE001
        meldung(request, f"Download fehlgeschlagen ({e}) – die Datei lässt sich auch von Hand herunterladen und hier "
                         "hochladen.", "fehler")
    return weiter("/einstellungen#tankkosten")


@router.post("/oil-bulletin/hochladen", dependencies=[Depends(auth.admin_erforderlich)])
def oil_bulletin_hochladen(request: Request, formular: FormData = Depends(schutz.formular_lesen),
                           db: Session = Depends(get_db)):
    """Historien-Datei des Oil Bulletin hochladen (wenn der Download nicht geht oder abgeschaltet ist)."""
    datei = formular.get("datei")
    inhalt = schutz.datei_lesen(datei)
    if not inhalt:
        meldung(request, "Bitte die Datei des Oil Bulletin auswählen.", "fehler")
        return weiter("/einstellungen#tankkosten")
    if zu_gross := schutz.zu_gross(inhalt):
        meldung(request, zu_gross, "fehler")
        return weiter("/einstellungen#tankkosten")
    try:
        ergebnis = oil_bulletin.laden_und_uebernehmen(db, "datei", inhalt)
        meldung(request, f"Spritpreise aus der Datei: {ergebnis.text}")
    except Exception as e:  # noqa: BLE001
        meldung(request, f"Datei nicht übernommen: {e}", "fehler")
    return weiter("/einstellungen#tankkosten")


@router.post("/spritpreis", dependencies=[Depends(auth.admin_erforderlich)])
def spritpreis_anlegen(request: Request, gueltig_ab: str = Form(""), preis: str = Form(""),
                       db: Session = Depends(get_db)):
    try:
        ab = date.fromisoformat(gueltig_ab)
        wert = decimal_lesen(preis)
        if wert is None or not 0 < wert < 100:
            raise ValueError
    except ValueError:
        meldung(request, "Spritpreis nicht gespeichert: bitte Datum und Preis je Liter angeben.", "fehler")
        return weiter("/einstellungen#tankkosten")
    vorhanden = db.scalar(select(Spritpreis).where(Spritpreis.gueltig_ab == ab))
    if vorhanden:
        vorhanden.preis = wert
    else:
        db.add(Spritpreis(gueltig_ab=ab, preis=wert))
    db.commit()
    meldung(request, f"Spritpreis ab {ab:%d.%m.%Y}: {zahl(wert, 3)} €/l gespeichert.")
    return weiter("/einstellungen#tankkosten")


@router.post("/spritpreis/{preis_id}/loeschen", dependencies=[Depends(auth.admin_erforderlich)])
def spritpreis_loeschen(request: Request, preis_id: int, db: Session = Depends(get_db)):
    p = db.get(Spritpreis, preis_id)
    if p is None:
        raise HTTPException(404, "Spritpreis nicht gefunden")
    db.delete(p)
    db.commit()
    meldung(request, "Spritpreis entfernt.")
    return weiter("/einstellungen#tankkosten")


# ------------------------------------------------------------------ Steuersätze (nur Admin)

@router.post("/steuersatz", dependencies=[Depends(auth.admin_erforderlich)])
def steuersatz_anlegen(request: Request, land: str = Form(""), gueltig_ab: str = Form(""), satz: str = Form(""),
                       db: Session = Depends(get_db)):
    try:
        ab = date.fromisoformat(gueltig_ab)
        wert = decimal_lesen(satz)
        if land not in LAENDER or wert is None or not 0 <= wert < 100:
            raise ValueError
    except ValueError:
        meldung(request, "Steuersatz nicht gespeichert: bitte Land, Datum und einen Satz zwischen 0 und 100 % angeben.",
                "fehler")
        return weiter("/einstellungen#steuersaetze")
    vorhanden = db.scalar(select(Steuersatz).where(Steuersatz.land == land, Steuersatz.gueltig_ab == ab))
    if vorhanden:
        vorhanden.satz = wert
    else:
        db.add(Steuersatz(land=land, gueltig_ab=ab, satz=wert))
    kosten.neu_berechnen(db)
    db.commit()
    meldung(request, f"Steuersatz {LAENDER[land]} ab {ab:%d.%m.%Y}: {zahl(wert, 1)} % gespeichert.")
    return weiter("/einstellungen#steuersaetze")


@router.post("/steuersatz/{satz_id}/loeschen", dependencies=[Depends(auth.admin_erforderlich)])
def steuersatz_loeschen(request: Request, satz_id: int, db: Session = Depends(get_db)):
    s = db.get(Steuersatz, satz_id)
    if s is None:
        raise HTTPException(404, "Steuersatz nicht gefunden")
    db.delete(s)
    kosten.neu_berechnen(db)
    db.commit()
    meldung(request, "Steuersatz entfernt.")
    return weiter("/einstellungen#steuersaetze")


# ------------------------------------------------------------------ CPO-Liste für AC/DC (nur Admin)

def _cpo_liste(db: Session) -> dict:
    """Einträge mit der Zahl der Vorgänge, die sie bestimmen, und Vorschläge: häufige CPO ohne AC/DC der Rechnung."""
    eintraege = db.scalars(select(CpoStromart).order_by(CpoStromart.name)).all()
    regeln = stromart.cpo_regeln(db)
    treffer: dict[int, int] = {}
    vorschlaege = []
    for betreiber, quelle, anzahl in db.execute(
            select(Ladevorgang.betreiber_id, Ladevorgang.stromart_quelle, func.count())
            .where(Ladevorgang.betreiber_id.is_not(None),
                   Ladevorgang.stromart_quelle.is_distinct_from("rechnung"))
            .group_by(Ladevorgang.betreiber_id, Ladevorgang.stromart_quelle)):
        eintrag = stromart.cpo_eintrag(regeln, betreiber)
        if quelle == "cpo" and eintrag:
            treffer[eintrag.id] = treffer.get(eintrag.id, 0) + anzahl
        vorschlaege.append((betreiber, anzahl, eintrag is not None))
    zusammen: dict[str, list] = {}
    for betreiber, anzahl, bekannt in vorschlaege:
        z = zusammen.setdefault(betreiber, [betreiber, 0, bekannt])
        z[1] += anzahl
    return {"eintraege": eintraege, "treffer": treffer, "betroffen": stromart.betroffen(db),
            "vorschlaege": sorted(zusammen.values(), key=lambda z: (-z[1], z[0]))[:15]}


def _stromart_neu(db: Session) -> int:
    with protokoll.kontext(db, "AC/DC neu bestimmt (CPO-Liste, Vorgabe des MSP, Ø-Leistung)"):
        return stromart.neu_bestimmen(db)


@router.post("/cpo-stromart", dependencies=[Depends(auth.admin_erforderlich)])
def cpo_stromart_speichern(request: Request, name: str = Form(""), kennungen: str = Form(""), art: str = Form(""),
                           db: Session = Depends(get_db)):
    """Eintrag anlegen – oder ändern, wenn es den Namen schon gibt."""
    name = " ".join(name.split())[:60]
    liste = []
    for teil in re.split(r"[,;\s]+", kennungen):
        if (k := stromart.kennung_normieren(teil)) and k not in liste:
            liste.append(k)
    if not name or stromart.wert(art) is None:
        meldung(request, "CPO nicht gespeichert: bitte einen Namen und AC oder DC angeben.", "fehler")
        return weiter("/einstellungen#cpo-stromart")
    alle = db.scalars(select(CpoStromart)).all()
    eintrag = next((e for e in alle if e.name.casefold() == name.casefold()), None)
    for anderer in alle:
        doppelt = [k for k in liste if anderer is not eintrag and k.casefold() in
                   {x.casefold() for x in [*anderer.kennungen, anderer.name]}]
        if doppelt:
            meldung(request, f"CPO nicht gespeichert: {', '.join(doppelt)} gehört schon zu „{anderer.name}“.", "fehler")
            return weiter("/einstellungen#cpo-stromart")
    if eintrag is None:
        eintrag = CpoStromart(name=name)
        db.add(eintrag)
    eintrag.name, eintrag.kennungen, eintrag.stromart = name, liste, art
    db.flush()
    n = _stromart_neu(db)
    db.commit()
    meldung(request, f"CPO „{name}“ = immer {art} gespeichert" + (f" – AC/DC von {anzahl_text(n, 'Ladevorgang', dativ=True)} neu bestimmt." if n else "."))
    return weiter("/einstellungen#cpo-stromart")


@router.post("/cpo-stromart/{eintrag_id}/loeschen", dependencies=[Depends(auth.admin_erforderlich)])
def cpo_stromart_loeschen(request: Request, eintrag_id: int, db: Session = Depends(get_db)):
    eintrag = db.get(CpoStromart, eintrag_id)
    if eintrag is None:
        raise HTTPException(404, "Eintrag nicht gefunden")
    name = eintrag.name
    db.delete(eintrag)
    db.flush()
    n = _stromart_neu(db)
    db.commit()
    meldung(request, f"CPO „{name}“ entfernt" + (f" – AC/DC von {anzahl_text(n, 'Ladevorgang', dativ=True)} neu bestimmt." if n else "."))
    return weiter("/einstellungen#cpo-stromart")


@router.post("/stromart-neu-bestimmen", dependencies=[Depends(auth.admin_erforderlich)])
def stromart_neu_bestimmen(request: Request, db: Session = Depends(get_db)):
    n = _stromart_neu(db)
    db.commit()
    meldung(request, f"AC/DC von {anzahl_text(n, 'Ladevorgang', dativ=True)} neu bestimmt." if n else "AC/DC geprüft – keine Änderungen.")
    return weiter("/einstellungen#cpo-stromart")


# ------------------------------------------------------------------ Fuhrparkrichtlinie (Fassungen, Zurücksetzen)

def _richtlinie(db: Session) -> dict:
    anzahl = dict(db.execute(select(RichtlinieKenntnisnahme.fassung_id, func.count())
                             .where(RichtlinieKenntnisnahme.fassung_id.is_not(None))
                             .group_by(RichtlinieKenntnisnahme.fassung_id)).all())
    return {"fassungen": nachweise.fassungen(db), "aktuell": nachweise.aktuelle_fassung(db),
            "resets": nachweise.resets(db), "anzahl": anzahl}


def _fassung(db: Session, fassung_id: int) -> RichtlinieFassung:
    fassung = db.get(RichtlinieFassung, fassung_id)
    if fassung is None:
        raise HTTPException(404, "Fassung nicht gefunden")
    return fassung


@router.get("/richtlinie/{fassung_id}/datei")
def richtlinie_datei(fassung_id: int, db: Session = Depends(get_db)):
    """PDF einer Fassung im Browser öffnen (alle Rollen)."""
    from app.services.importe import upload_verzeichnis
    fassung = _fassung(db, fassung_id)
    pfad = upload_verzeichnis() / fassung.datei_pfad
    if not pfad.exists():
        raise HTTPException(404, "Datei nicht mehr vorhanden")
    return schutz.datei_antwort(pfad, fassung.dateiname, True)


@router.post("/richtlinie", dependencies=[Depends(auth.admin_erforderlich)])
def richtlinie_hochladen(request: Request, formular: FormData = Depends(schutz.formular_lesen),
                         db: Session = Depends(get_db)):
    """Neue Fassung hochladen; die Rückfrage „alle neu bestätigen?“ ist Pflicht (ja = zurücksetzen)."""
    datei = formular.get("datei")
    inhalt = schutz.datei_lesen(datei)
    antwort = str(formular.get("zuruecksetzen", ""))
    try:
        fassung, anzahl = nachweise.fassung_hochladen(
            db, getattr(datei, "filename", "") or "", inhalt, str(formular.get("bezeichnung", "")),
            datum_lesen(str(formular.get("gueltig_ab", ""))), {"ja": True, "nein": False}.get(antwort))
    except ValueError as e:
        db.rollback()
        meldung(request, f"Fassung nicht hochgeladen: {e}", "fehler")
        return weiter("/einstellungen#richtlinie")
    db.commit()
    if anzahl is None:
        meldung(request, f"Fuhrparkrichtlinie „{fassung.bezeichnung}“ hochgeladen – bisherige Kenntnisnahmen gelten weiter.")
    else:
        meldung(request, f"Fuhrparkrichtlinie „{fassung.bezeichnung}“ hochgeladen und Kenntnisnahmen zurückgesetzt: "
                         f"{anzahl} aktive Fahrer:innen müssen die neue Fassung bestätigen (unter „Aufgaben“).")
    return weiter("/einstellungen#richtlinie")


@router.post("/richtlinie/zuruecksetzen", dependencies=[Depends(auth.admin_erforderlich)])
def richtlinie_zuruecksetzen(request: Request, db: Session = Depends(get_db)):
    anzahl = nachweise.zuruecksetzen(db, "von Hand")
    db.commit()
    meldung(request, f"Kenntnisnahmen der Fuhrparkrichtlinie zurückgesetzt: {anzahl} aktive Fahrer:innen müssen "
                     "erneut bestätigen (unter „Aufgaben“).")
    return weiter("/einstellungen#richtlinie")


@router.post("/richtlinie/{fassung_id}/loeschen", dependencies=[Depends(auth.admin_erforderlich)])
def richtlinie_loeschen(request: Request, fassung_id: int, db: Session = Depends(get_db)):
    """Falsch hochgeladene Fassung entfernen – nur ohne Kenntnisnahmen; ein Zurücksetzen mit ihr bleibt bestehen."""
    from app.services.importe import datei_frei
    fassung = _fassung(db, fassung_id)
    if not nachweise.fassung_loeschbar(db, fassung):
        meldung(request, f"„{fassung.bezeichnung}“ hat Kenntnisnahmen und bleibt erhalten.", "fehler")
        return weiter("/einstellungen#richtlinie")
    name, pfad = fassung.bezeichnung, fassung.datei_pfad
    db.delete(fassung)
    db.flush()
    frei = datei_frei(db, pfad)
    db.commit()
    if frei is not None:
        frei.unlink(missing_ok=True)
    meldung(request, f"Fassung „{name}“ entfernt.")
    return weiter("/einstellungen#richtlinie")


@router.post("/ust-nachtragen", dependencies=[Depends(auth.admin_erforderlich)])
def ust_nachtragen(request: Request, db: Session = Depends(get_db)):
    """USt. aus den gespeicherten Originalrechnungen nachtragen (services/ust_nachtrag.py)."""
    from app.services import ust_nachtrag
    bericht = ust_nachtrag.nachtragen(db)
    app_einstellungen.speichern(db, {"ust_nachgetragen": date.today().isoformat()})
    db.commit()
    meldung(request, bericht.text, "warnung" if bericht.fehler else "info")
    return weiter("/einstellungen#steuersaetze")


# ------------------------------------------------------------------ Backup (nur Admin; Zeitplan über „Speichern“)

@router.post("/backup/erstellen", dependencies=[Depends(auth.admin_erforderlich)])
def backup_erstellen(request: Request, db: Session = Depends(get_db)):
    try:
        datei = backup.erstellen(db, "manuell")
    except backup.BackupFehler as e:
        meldung(request, f"Sicherung fehlgeschlagen: {e}", "fehler")
    else:
        backup.protokollieren(db, "erstellt", datei.name, {"Art": [None, "manuell"]})
        db.commit()
        meldung(request, f"Sicherung {datei.name} erstellt ({datei.stat().st_size / 1048576:.1f} MB"
                         f"{', verschlüsselt' if datei.name.endswith('.enc') else ', unverschlüsselt'}).")
    return weiter("/einstellungen#backup")


@router.get("/backup/{name}/datei",
            dependencies=[Depends(auth.admin_erforderlich), Depends(auth.passwort_frisch)])
def backup_herunterladen(name: str):
    s = backup.finden(name)
    if s is None:
        raise HTTPException(404, "Sicherung nicht gefunden")
    return FileResponse(s.datei, filename=s.datei.name, media_type="application/octet-stream")


@router.post("/backup/{name}/loeschen",
             dependencies=[Depends(auth.admin_erforderlich), Depends(auth.passwort_frisch)])
def backup_loeschen(request: Request, name: str, db: Session = Depends(get_db)):
    if backup.loeschen(name):
        backup.protokollieren(db, "geloescht", name)
        db.commit()
        meldung(request, f"Sicherung {name} gelöscht.")
    else:
        meldung(request, "Sicherung nicht gefunden.", "fehler")
    return weiter("/einstellungen#backup")


# ------------------------------------------------------------------ E-Mail: Testmail (nur Admin)

@router.post("/mail/test", dependencies=[Depends(auth.admin_erforderlich)])
def mail_test(request: Request, an: str = Form(""), db: Session = Depends(get_db)):
    try:
        adresse = email_lesen(an)
    except ValueError as e:
        meldung(request, f"Testmail: {e}", "fehler")
        return weiter("/einstellungen#email")
    if not adresse:
        meldung(request, "Testmail: bitte eine Empfängeradresse angeben.", "fehler")
        return weiter("/einstellungen#email")
    try:
        mail.senden(db, adresse, "Ladefalke – Testmail",
                    "Diese Testmail bestätigt, dass der Mail-Versand von Ladefalke funktioniert.\n\n"
                    f"Gesendet von {request.state.benutzer.name} über die Einstellungen.")
    except mail.MailFehler as e:
        meldung(request, f"Testmail fehlgeschlagen: {e}", "fehler")
    else:
        meldung(request, f"Testmail an {adresse} gesendet.")
    db.commit()  # Protokolleintrag des Versands
    return weiter("/einstellungen#email")


# ------------------------------------------------------------------ Syslog: Testmeldung (nur Admin)

@router.post("/syslog/test", dependencies=[Depends(auth.admin_erforderlich)])
def syslog_test(request: Request, db: Session = Depends(get_db)):
    k = syslog.konfiguration(app_einstellungen.laden(db))
    try:
        syslog.testen(k, request.state.benutzer.name)
    except syslog.SyslogFehler as e:
        meldung(request, f"Syslog-Testmeldung fehlgeschlagen: {e}", "fehler")
    else:
        meldung(request, f"Syslog-Testmeldung an {k.server}:{k.port} ({syslog.PROTOKOLLE[k.protokoll]}) gesendet"
                         + (" – bei UDP ohne Empfangsbestätigung, bitte im Log des Servers nachsehen." if k.protokoll == "udp" else "."))
    return weiter("/einstellungen#protokoll")
