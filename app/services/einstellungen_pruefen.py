# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Formular der Einstellungen lesen und prüfen: je Feld eine Zeile in den Tabellen unten (Schalter, Vorgabe, Regel).

`lesen` liefert die Formularwerte (auch zum erneuten Anzeigen nach einem Fehler), `pruefen` daraus die Werte für
app_einstellungen.speichern und die Fehler je Feld. Passwort und CA-Zertifikat stehen nie in den Formularwerten.
"""
import re
import ssl
from collections.abc import Mapping
from decimal import Decimal

from app.formatierung import decimal_lesen, email_lesen
from app.services import geheim, mail, oil_bulletin, syslog
from app.services.app_einstellungen import AUFGABEN_INTERVALLE, BACKUP_ZEITPLAENE, TLP
from app.services.evse import LAENDER

FEATURES = ("feature_fuehrerschein", "feature_richtlinie", "feature_vignette", "feature_streckenmaut",
            "feature_kartenpruefung", "feature_co2e", "feature_tank", "oil_bulletin_auto", "geodaten_auto",
            "update_pruefen")
SCHALTER = FEATURES + (
    "report_auto", "report_auto_fahrer", "report_auto_zusammenfassung", "report_auto_laengere", "report_auto_karten_cpo",
    "report_auto_flottenbilanz", "aufgaben_auto_an", "aufgaben_auto_nur_offen", "zuordnungen_auto_an",
    "syslog_aenderungen", "syslog_app", "syslog_werte")
# Textfelder mit dem Wert, der bei leerem oder fehlendem Feld gilt
VORGABEN = {
    "topliste_m": "", "topliste_mindestmenge": "", "firmenland": "AT", "vorsteuer_prozent": "100", "co2e_strom": "",
    "co2e_verbrauch_e": "20", "co2e_verbrauch_verbrenner": "7,4", "co2e_verbrenner": "3,2", "sprit_art": "diesel",
    "plausibel_ac_max_kw": "12", "plausibel_dc_min_kw": "10", "plausibel_dc_max_kw": "1000",
    "schaetzung_ac_kw": "11", "schaetzung_dc_kw": "90", "schaetzung_obergrenze_kwh": "50",
    "leasing_dauer_monate": "36", "leasing_vorwarnung_tage": "90", "fuehrerschein_intervall_monate": "6",
    "fuehrerschein_vorwarnung_tage": "30", "richtlinie_intervall_monate": "6", "richtlinie_vorwarnung_tage": "30",
    "vignette_vorwarnung_tage": "30", "streckenmaut_vorwarnung_tage": "30", "karten_min": "1", "karten_max": "1",
    "backup_zeitplan": "aus", "backup_wochentag": "6", "backup_uhrzeit": "02:00", "backup_behalten": "7",
    "mail_server": "", "mail_port": "587", "mail_verbindung": "starttls", "mail_benutzer": "", "mail_absender": "",
    "mail_absender_name": "Ladefalke", "mail_antwort_an": "", "report_tlp": "", "report_auto_tag": "5",
    "report_auto_uhrzeit": "08:00", "aufgaben_auto": "woechentlich", "aufgaben_auto_wochentag": "0",
    "aufgaben_auto_tag": "1", "aufgaben_auto_uhrzeit": "07:00", "zuordnungen_auto": "monatlich",
    "zuordnungen_auto_wochentag": "0", "zuordnungen_auto_tag": "0", "zuordnungen_auto_uhrzeit": "07:00",
    "protokoll_aufbewahrung_jahre": "3", "syslog_server": "", "syslog_port": "514", "syslog_protokoll": "tcp",
    "syslog_format": "5424", "syslog_facility": "local0", "syslog_hostname": ""}

# ------------------------------------------------------------------ Regeln je Feld

# ganze Zahlen: (kleinster, größter Wert, Meldung außerhalb); None = unbegrenzt
GROESSER_0 = (1, None, "Bitte einen Wert größer 0 angeben.")
AB_0 = (0, None, "")
PORT = (1, 65535, "Bitte einen Port zwischen 1 und 65535 angeben.")
GANZZAHLEN = {
    "leasing_dauer_monate": GROESSER_0, "leasing_vorwarnung_tage": AB_0, "fuehrerschein_intervall_monate": GROESSER_0,
    "fuehrerschein_vorwarnung_tage": AB_0, "backup_behalten": GROESSER_0, "protokoll_aufbewahrung_jahre": GROESSER_0,
    "vignette_vorwarnung_tage": AB_0, "streckenmaut_vorwarnung_tage": AB_0, "karten_min": AB_0, "karten_max": AB_0,
    "richtlinie_intervall_monate": AB_0, "richtlinie_vorwarnung_tage": AB_0}
ZAHLEN_MIT_GRENZEN = {
    "mail_port": PORT, "syslog_port": PORT, "backup_wochentag": (0, 6, "Bitte einen Wochentag wählen."),
    "report_auto_tag": (1, 28, "Bitte einen Tag zwischen 1 und 28 angeben."),
    **{f"{plan}_auto_tag": (0, 28, "Bitte einen Tag zwischen 1 und 28 oder den Monatsletzten wählen.")
       for plan in ("aufgaben", "zuordnungen")}}  # 0 = Monatsletzter
# Dezimalzahlen: (Pflicht, muss größer 0 sein)
DEZIMAL = {
    "topliste_m": (False, False), "topliste_mindestmenge": (True, False), "plausibel_ac_max_kw": (True, False),
    "plausibel_dc_min_kw": (True, False), "plausibel_dc_max_kw": (True, False), "schaetzung_ac_kw": (True, True),
    "schaetzung_dc_kw": (True, True), "schaetzung_obergrenze_kwh": (True, True), "co2e_strom": (False, False),
    "co2e_verbrauch_e": (True, True), "co2e_verbrauch_verbrenner": (True, False), "co2e_verbrenner": (True, False),
    "vorsteuer_prozent": (True, False)}
AUSWAHL = {
    "backup_zeitplan": (BACKUP_ZEITPLAENE, "Bitte einen Zeitplan wählen."),
    "mail_verbindung": (mail.VERBINDUNGEN, "Bitte eine Verbindungsart wählen."),
    "aufgaben_auto": (AUFGABEN_INTERVALLE, "Bitte ein Intervall wählen."),
    "zuordnungen_auto": (AUFGABEN_INTERVALLE, "Bitte ein Intervall wählen."),
    "report_tlp": ({"", *TLP}, "Bitte eine TLP-Stufe wählen."),
    "syslog_protokoll": (syslog.PROTOKOLLE, "Bitte eine Verbindungsart wählen."),
    "syslog_format": (syslog.FORMATE, "Bitte ein Format wählen."),
    "syslog_facility": (syslog.FACILITIES, "Bitte eine Facility wählen."),
    "firmenland": (LAENDER, "Bitte ein Land wählen.")}
UHRZEITEN = ("backup_uhrzeit", "report_auto_uhrzeit", "aufgaben_auto_uhrzeit", "zuordnungen_auto_uhrzeit")
ADRESSEN = ("mail_absender", "mail_antwort_an")
# Textfelder: erlaubtes Muster (leer ist immer erlaubt), Meldung
TEXTE = {
    "mail_server": (r"[A-Za-z0-9.-]+", "Bitte nur den Servernamen angeben, z. B. smtp.example.com."),
    "mail_benutzer": (r".*", ""), "mail_absender_name": (r".*", ""),
    "syslog_server": (r"[A-Za-z0-9.:-]+",
                      "Bitte nur den Servernamen oder die IP-Adresse angeben, z. B. syslog.example.com."),
    "syslog_hostname": (r"[A-Za-z0-9._-]{1,255}", "Bitte nur Buchstaben, Ziffern, Punkt, Binde- und Unterstrich.")}


def lesen(formular: Mapping) -> dict:
    """Formularwerte: Schalter als bool, alles andere als Text ohne Leerraum am Rand."""
    return {feld: bool(formular.get(feld)) for feld in SCHALTER} | {
        feld: (str(formular.get(feld) or "") or vorgabe).strip() for feld, vorgabe in VORGABEN.items()}


def _ganzzahl(text: str, grenzen: tuple, keine_zahl: str) -> str:
    kleinste, groesste, meldung = grenzen
    if not (text.isascii() and text.isdigit()):
        raise ValueError(keine_zahl)
    if int(text) < kleinste or groesste is not None and int(text) > groesste:
        raise ValueError(meldung)
    return str(int(text))


def _dezimal(text: str, pflicht: bool, groesser_0: bool) -> str:
    wert = decimal_lesen(text)
    if wert is None:
        if pflicht:
            raise ValueError("Bitte einen Wert angeben.")
        return ""
    if wert < 0:
        raise ValueError("Der Wert darf nicht negativ sein.")
    if wert == 0 and groesser_0:
        raise ValueError("Bitte einen Wert größer 0 angeben.")
    return str(wert)


def _auswahl(text: str, erlaubt, meldung: str) -> str:
    if text not in erlaubt:
        raise ValueError(meldung)
    return text


def _uhrzeit(text: str, beispiel: str) -> str:
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text):
        raise ValueError(f"Bitte eine Uhrzeit wie {beispiel} angeben.")
    return text


def _text(text: str, muster: str, meldung: str) -> str:
    if text and not re.fullmatch(muster, text, re.DOTALL):
        raise ValueError(meldung)
    return text


def _ca(pem: str) -> str:
    try:
        if "BEGIN CERTIFICATE" not in pem:
            raise ValueError
        ssl.create_default_context(cadata=pem)
    except (ValueError, ssl.SSLError):
        raise ValueError("Bitte ein CA-Zertifikat im PEM-Format einfügen (-----BEGIN CERTIFICATE----- …).") from None
    return pem


def pruefen(werte: dict, formular: Mapping) -> tuple[dict[str, str], dict[str, str]]:
    """(Werte zum Speichern, Fehler je Feld). `formular` nur für Passwort und CA (leer = bisherige behalten)."""
    daten = {feld: "1" if werte[feld] else "" for feld in SCHALTER}
    fehler: dict[str, str] = {}

    def feld_pruefen(feld: str, regel, *argumente) -> None:
        try:
            daten[feld] = regel(werte[feld], *argumente)
        except ValueError as e:
            fehler[feld] = str(e)

    for feld, grenzen in GANZZAHLEN.items():
        feld_pruefen(feld, _ganzzahl, grenzen, "Bitte eine ganze Zahl angeben.")
    for feld, grenzen in ZAHLEN_MIT_GRENZEN.items():
        feld_pruefen(feld, _ganzzahl, grenzen, grenzen[2])
    for feld, regel in DEZIMAL.items():
        feld_pruefen(feld, _dezimal, *regel)
    for feld, regel in AUSWAHL.items():
        feld_pruefen(feld, _auswahl, *regel)
    for feld in UHRZEITEN:
        feld_pruefen(feld, _uhrzeit, VORGABEN[feld])
    for feld, regel in TEXTE.items():
        feld_pruefen(feld, _text, *regel)
    for feld in ADRESSEN:
        feld_pruefen(feld, lambda adresse: email_lesen(adresse) or "")
    # Unbekanntes still auf die Vorgabe
    for plan in ("aufgaben", "zuordnungen"):
        tag = werte[f"{plan}_auto_wochentag"]
        daten[f"{plan}_auto_wochentag"] = tag if tag in [str(i) for i in range(7)] else "0"
    daten["sprit_art"] = werte["sprit_art"] if werte["sprit_art"] in oil_bulletin.ARTEN else "diesel"

    _geheimes(formular, daten, fehler)
    _zusammenhaenge(werte, daten, fehler)
    return daten, fehler


def _geheimes(formular: Mapping, daten: dict, fehler: dict) -> None:
    """Mail-Passwort und CA nur bei Eingabe ändern bzw. auf Wunsch entfernen."""
    if formular.get("syslog_ca_entfernen"):
        daten["syslog_ca"] = ""
    elif ca := str(formular.get("syslog_ca") or "").strip():
        try:
            daten["syslog_ca"] = _ca(ca)
        except ValueError as e:
            fehler["syslog_ca"] = str(e)
    if formular.get("mail_passwort_entfernen"):
        daten["mail_passwort"] = ""
    elif passwort := formular.get("mail_passwort"):
        daten["mail_passwort"] = geheim.verschluesseln(str(passwort))


def _zusammenhaenge(werte: dict, daten: dict, fehler: dict) -> None:
    """Regeln über mehrere Felder – nur, wenn die Felder für sich gültig sind."""
    if "karten_min" in daten and "karten_max" in daten and int(daten["karten_max"]) < int(daten["karten_min"]):
        fehler["karten_max"] = "Das Maximum darf nicht kleiner als das Minimum sein."
    if werte["feature_co2e"] and daten.get("co2e_strom") == "":
        fehler["co2e_strom"] = "Bitte den Emissionsfaktor des Stroms angeben (oder die Schätzung ausschalten)."
    if "vorsteuer_prozent" in daten and Decimal(daten["vorsteuer_prozent"]) > 100:
        fehler["vorsteuer_prozent"] = "Bitte einen Wert zwischen 0 und 100 % angeben."
    if "plausibel_dc_min_kw" in daten and "plausibel_dc_max_kw" in daten and \
            Decimal(daten["plausibel_dc_min_kw"]) >= Decimal(daten["plausibel_dc_max_kw"]):
        fehler["plausibel_dc_max_kw"] = "Die Obergrenze für DC muss über der Untergrenze liegen."
    if "plausibel_ac_max_kw" in daten and "plausibel_dc_min_kw" in daten and \
            Decimal(daten["plausibel_ac_max_kw"]) < Decimal(daten["plausibel_dc_min_kw"]):
        fehler["plausibel_ac_max_kw"] = ("Darf nicht unter „DC unplausibel unter“ liegen – Ladevorgänge dazwischen wären "
                                         "sowohl als AC als auch als DC unplausibel.")
