# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Nachweise je Fahrer:in: Führerscheinkontrollen und Kenntnisnahmen der Fuhrparkrichtlinie (ADR 0034).

- Jede Kontrolle bzw. Kenntnisnahme ist ein eigener Eintrag (Datum, Notiz, wer hat es wann erfasst); die Fahrer:in
  trägt die jeweils letzte als Datum (`fahrer.fuehrerschein_kontrolle`, `fahrer.richtlinie_kenntnisnahme`) – daraus
  rechnen Fristen, Hinweise und Mails (services/fristen.py).
- Fuhrparkrichtlinie in Fassungen (PDF, im Upload-Verzeichnis). Eine Kenntnisnahme gehört zu der Fassung, die an
  ihrem Tag galt.
- Zurücksetzen (bei einer neuen Fassung nach Rückfrage oder von Hand): ein Eintrag mit Datum; danach zählen nur
  Kenntnisnahmen ab diesem Tag. Gelöscht wird nichts – die Historie bleibt für den Report vollständig.
"""
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import schutz
from app.config import heute
from app.models import Fahrer, Fuehrerscheinkontrolle, RichtlinieFassung, RichtlinieKenntnisnahme, RichtlinieReset
from app.services import protokoll


class NachweisFehler(ValueError):
    pass


def _wer(db: Session) -> str:
    return protokoll._wer(db)[1]


def _datum_pruefen(datum: date | None, was: str) -> date:
    if datum is None:
        raise NachweisFehler(f"Bitte das Datum der {was} angeben.")
    if datum > heute():
        raise NachweisFehler(f"Die {was} kann nicht in der Zukunft liegen.")
    return datum


def _notiz(text: str | None) -> str | None:
    return (text or "").strip()[:200] or None


# ------------------------------------------------------------------ Führerscheinkontrolle

def kontrolle_eintragen(db: Session, fahrer: Fahrer, datum: date | None, notiz: str = "") -> Fuehrerscheinkontrolle:
    eintrag = Fuehrerscheinkontrolle(fahrer=fahrer, datum=_datum_pruefen(datum, "Kontrolle"), notiz=_notiz(notiz),
                                     erfasst_von=_wer(db))
    db.add(eintrag)
    db.flush()
    _letzte_nachfuehren(db, fahrer)
    return eintrag


def kontrollen(db: Session, fahrer_id: int) -> list[Fuehrerscheinkontrolle]:
    return list(db.scalars(select(Fuehrerscheinkontrolle).where(Fuehrerscheinkontrolle.fahrer_id == fahrer_id)
                           .order_by(Fuehrerscheinkontrolle.datum.desc(), Fuehrerscheinkontrolle.id.desc())))


# ------------------------------------------------------------------ Fuhrparkrichtlinie

def fassung_am(db: Session, tag: date) -> RichtlinieFassung | None:
    """Die an diesem Tag gültige Fassung (jüngstes „gültig ab“ bis zu diesem Tag)."""
    return db.scalar(select(RichtlinieFassung).where(RichtlinieFassung.gueltig_ab <= tag)
                     .order_by(RichtlinieFassung.gueltig_ab.desc(), RichtlinieFassung.id.desc()).limit(1))


def aktuelle_fassung(db: Session) -> RichtlinieFassung | None:
    return fassung_am(db, heute())


def fassungen(db: Session) -> list[RichtlinieFassung]:
    return list(db.scalars(select(RichtlinieFassung)
                           .order_by(RichtlinieFassung.gueltig_ab.desc(), RichtlinieFassung.id.desc())))


def letzter_reset(db: Session) -> date | None:
    """Tag des letzten Zurücksetzens: Kenntnisnahmen davor zählen nicht mehr."""
    return db.scalar(select(func.max(RichtlinieReset.datum)))


def resets(db: Session) -> list[RichtlinieReset]:
    return list(db.scalars(select(RichtlinieReset).order_by(RichtlinieReset.datum.desc(), RichtlinieReset.id.desc())))


def kenntnisnahme_eintragen(db: Session, fahrer: Fahrer, datum: date | None, notiz: str = "") -> RichtlinieKenntnisnahme:
    tag = _datum_pruefen(datum, "Kenntnisnahme")
    eintrag = RichtlinieKenntnisnahme(fahrer=fahrer, datum=tag, fassung=fassung_am(db, tag), notiz=_notiz(notiz),
                                      erfasst_von=_wer(db))
    db.add(eintrag)
    db.flush()
    _letzte_nachfuehren(db, fahrer)
    return eintrag


def kenntnisnahmen(db: Session, fahrer_id: int) -> list[RichtlinieKenntnisnahme]:
    return list(db.scalars(select(RichtlinieKenntnisnahme).where(RichtlinieKenntnisnahme.fahrer_id == fahrer_id)
                           .order_by(RichtlinieKenntnisnahme.datum.desc(), RichtlinieKenntnisnahme.id.desc())))


def zuruecksetzen(db: Session, grund: str = "", fassung: RichtlinieFassung | None = None) -> int:
    """Kenntnisnahmen für alle zurücksetzen (ab heute zählen nur neue); liefert die Zahl der aktiven Personen, deren
    Kenntnisnahme damit nicht mehr gilt."""
    tag = heute()
    vorher = letzter_reset(db)
    betroffen = db.scalar(select(func.count()).select_from(Fahrer).where(
        Fahrer.aktiv, Fahrer.richtlinie_kenntnisnahme.is_not(None), Fahrer.richtlinie_kenntnisnahme < tag,
        *([Fahrer.richtlinie_kenntnisnahme >= vorher] if vorher else []))) or 0
    db.add(RichtlinieReset(datum=tag, fassung=fassung, grund=_notiz(grund), erfasst_von=_wer(db)))
    db.flush()
    return betroffen


def fassung_hochladen(db: Session, dateiname: str, inhalt: bytes, bezeichnung: str, gueltig_ab: date | None,
                      zuruecksetzen_: bool | None) -> tuple[RichtlinieFassung, int | None]:
    """Neue Fassung (PDF) ablegen; `zuruecksetzen_` ist die Antwort auf die Rückfrage (None = nicht beantwortet).
    Liefert (Fassung, Anzahl zurückgesetzter Kenntnisnahmen bzw. None ohne Zurücksetzen)."""
    from app.services.importe import datei_ablegen
    bezeichnung = (bezeichnung or "").strip()[:200]
    if not inhalt:
        raise NachweisFehler("Bitte die PDF-Datei der Fuhrparkrichtlinie auswählen.")
    if not inhalt.startswith(b"%PDF-"):
        raise NachweisFehler("Die Fuhrparkrichtlinie muss ein PDF sein.")
    if fehler := schutz.zu_gross(inhalt):
        raise NachweisFehler(fehler)
    if not bezeichnung:
        raise NachweisFehler("Bitte eine Bezeichnung angeben, z. B. „Fassung 3/2027“.")
    if gueltig_ab is None:
        raise NachweisFehler("Bitte angeben, ab wann die Fassung gilt.")
    if gueltig_ab > heute():
        raise NachweisFehler("„Gültig ab“ kann nicht in der Zukunft liegen – die Fassung bitte ab ihrem ersten Tag "
                             "hochladen.")
    if zuruecksetzen_ is None:
        raise NachweisFehler("Bitte beantworten, ob alle die neue Fassung erneut bestätigen müssen.")
    ablage, _ = datei_ablegen(dateiname or "fuhrparkrichtlinie.pdf", inhalt)
    fassung = RichtlinieFassung(bezeichnung=bezeichnung, gueltig_ab=gueltig_ab,
                                dateiname=(dateiname or "fuhrparkrichtlinie.pdf").rsplit("/", 1)[-1][:300],
                                datei_pfad=ablage, hochgeladen_von=_wer(db))
    db.add(fassung)
    db.flush()
    anzahl = zuruecksetzen(db, f"beim Hochladen von „{bezeichnung}“", fassung) if zuruecksetzen_ else None
    return fassung, anzahl


def fassung_loeschbar(db: Session, fassung: RichtlinieFassung) -> bool:
    """Nur eine Fassung ohne Kenntnisnahmen (z. B. falsch hochgeladen) lässt sich löschen."""
    return db.scalar(select(RichtlinieKenntnisnahme.id).where(RichtlinieKenntnisnahme.fassung_id == fassung.id)
                     .limit(1)) is None


# ------------------------------------------------------------------ gemeinsam

def eintrag_loeschen(db: Session, eintrag: Fuehrerscheinkontrolle | RichtlinieKenntnisnahme) -> None:
    fahrer = eintrag.fahrer
    db.delete(eintrag)
    db.flush()
    _letzte_nachfuehren(db, fahrer)


def _letzte_nachfuehren(db: Session, fahrer: Fahrer) -> None:
    """Letzte Kontrolle bzw. Kenntnisnahme an der Fahrer:in aus den Einträgen."""
    fahrer.fuehrerschein_kontrolle = db.scalar(select(func.max(Fuehrerscheinkontrolle.datum))
                                               .where(Fuehrerscheinkontrolle.fahrer_id == fahrer.id))
    fahrer.richtlinie_kenntnisnahme = db.scalar(select(func.max(RichtlinieKenntnisnahme.datum))
                                                .where(RichtlinieKenntnisnahme.fahrer_id == fahrer.id))


# ------------------------------------------------------------------ Report

@dataclass
class Zeile:
    """Ein Nachweis im Zeitraum (chronologisch)."""
    datum: date
    art: str  # "fuehrerschein" | "richtlinie"
    fahrer: Fahrer
    fassung: str | None
    notiz: str | None
    erfasst_am: object
    erfasst_von: str

    @property
    def art_text(self) -> str:
        return "Führerscheinkontrolle" if self.art == "fuehrerschein" else "Kenntnisnahme Fuhrparkrichtlinie"


@dataclass
class Stand:
    """Stand heute je aktiver Fahrer:in."""
    fahrer: Fahrer
    naechste_kontrolle: date | None = None
    stufe_kontrolle: str = ""
    kenntnisnahme_fassung: str | None = None
    naechste_kenntnisnahme: date | None = None
    stufe_kenntnisnahme: str = ""


@dataclass
class Bericht:
    zeilen: list[Zeile] = field(default_factory=list)
    stand: list[Stand] = field(default_factory=list)
    fassungen: list[RichtlinieFassung] = field(default_factory=list)
    resets: list[RichtlinieReset] = field(default_factory=list)
    aktuelle_fassung: RichtlinieFassung | None = None
    fuehrerschein: bool = False
    richtlinie: bool = False

    def anzahl(self, art: str) -> int:
        return sum(1 for z in self.zeilen if z.art == art)

    def offen(self, art: str) -> int:
        stufe = "stufe_kontrolle" if art == "fuehrerschein" else "stufe_kenntnisnahme"
        return sum(1 for s in self.stand if getattr(s, stufe))


def bericht(db: Session, von: date, bis: date, e) -> Bericht:
    """Nachweise im Zeitraum und Stand heute – nur für eingeschaltete Features (Einstellungen)."""
    from app.services.fristen import NIE, einstufen, naechste_kenntnisnahme, naechste_kontrolle
    b = Bericht(fuehrerschein=e.feature_fuehrerschein, richtlinie=e.feature_richtlinie)
    if b.fuehrerschein:
        for k in db.scalars(select(Fuehrerscheinkontrolle).where(Fuehrerscheinkontrolle.datum.between(von, bis))):
            b.zeilen.append(Zeile(k.datum, "fuehrerschein", k.fahrer, None, k.notiz, k.erfasst_am, k.erfasst_von))
    if b.richtlinie:
        for k in db.scalars(select(RichtlinieKenntnisnahme).where(RichtlinieKenntnisnahme.datum.between(von, bis))):
            b.zeilen.append(Zeile(k.datum, "richtlinie", k.fahrer, k.fassung.bezeichnung if k.fassung else None,
                                  k.notiz, k.erfasst_am, k.erfasst_von))
        b.fassungen, b.resets, b.aktuelle_fassung = fassungen(db), resets(db), aktuelle_fassung(db)
    b.zeilen.sort(key=lambda z: (z.datum, z.fahrer.name.lower(), z.art))
    reset = letzter_reset(db) if b.richtlinie else None
    # bestätigt ist die beim Eintragen gespeicherte Fassung – nicht die, die heute für das Datum gälte (eine später
    # hochgeladene, rückdatierte Fassung hat niemand bestätigt)
    letzte = {k.fahrer_id: k for k in db.scalars(select(RichtlinieKenntnisnahme).order_by(
        RichtlinieKenntnisnahme.datum, RichtlinieKenntnisnahme.id))} if b.richtlinie else {}
    for f in db.scalars(select(Fahrer).where(Fahrer.aktiv).order_by(Fahrer.name, Fahrer.id)):
        s = Stand(f)
        if b.fuehrerschein:
            s.naechste_kontrolle = naechste_kontrolle(f, e)
            s.stufe_kontrolle = einstufen(s.naechste_kontrolle, e.fuehrerschein_vorwarnung_tage)
        if b.richtlinie:
            n = naechste_kenntnisnahme(f, e, reset)
            s.naechste_kenntnisnahme = None if n == NIE else n
            s.stufe_kenntnisnahme = "" if n == NIE else einstufen(n, e.richtlinie_vorwarnung_tage)
            if (k := letzte.get(f.id)) is not None and k.fassung is not None:
                s.kenntnisnahme_fassung = k.fassung.bezeichnung
        b.stand.append(s)
    return b
