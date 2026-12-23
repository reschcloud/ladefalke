# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Import-Ablauf (SPEC Abschnitt 4): Hochladen → Vorschau → Bestätigen; Löschen macht alles rückgängig.

Die Vorschau wird bei jedem Aufruf neu aus der gespeicherten Datei berechnet (Parser sind
deterministisch); erst `bestaetigen` schreibt Ladevorgänge, Gebühren und neue Ladekarten.
"""
import hashlib
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.orm import Session

from app import schutz
from app.config import einstellungen
from app.formatierung import anzahl as anzahl_text, datum, geld, wurde
from app.models import (Fahrer, Fahrzeug, Gebuehr, Import, ImportStatus, KennungTyp, Ladeart, Ladekarte, Ladeort, Ladevorgang,
                        Msp, ZuordnungQuelle)
from app.parsers import PARSER
from app.parsers import basis
from app.services import app_einstellungen, protokoll, stromart
from app.services.aufloesung import fahrer_beim_laden, fahrzeug_fuer_karte, stichtag
from app.services import evse
from app.services.geokodierung import geokodieren
from app.services.ladeorte import ladeort_fuer
from app.services.ladeprofil import schaetzgrundlage
from app.services.schaetzung import kwh_schaetzen
from app.services.zuordnung import karten_zuordnung_am

class ImportFehler(ValueError):
    pass


class BereitsImportiert(ImportFehler):
    """Die hochgeladene Datei (gleicher Inhalt) wurde schon importiert; `import_` ist der bestehende Import."""

    def __init__(self, text: str, import_: "Import"):
        super().__init__(text)
        self.import_ = import_


def sperren(db: Session) -> None:
    """Import-Änderungen nacheinander ausführen (bis zum Commit): Zwei gleichzeitige Bestätigungen würden sonst
    dieselben Vorgänge und Gebühren jeweils noch nicht sehen und doppelt schreiben."""
    db.execute(text("SELECT pg_advisory_xact_lock(4712)"))


def upload_verzeichnis() -> Path:
    return Path(einstellungen().upload_dir)


def datei(imp: Import) -> Path:
    return upload_verzeichnis() / imp.datei_pfad


def datei_ablegen(dateiname: str, inhalt: bytes) -> tuple[str, str]:
    """Datei im Upload-Verzeichnis ablegen (Name = SHA-256 + Endung, gleicher Inhalt nur einmal); liefert
    (Ablagename, Hash). Gemeinsam für Importe, Pauschalen und die Fuhrparkrichtlinie."""
    datei_hash = hashlib.sha256(inhalt).hexdigest()
    verzeichnis = upload_verzeichnis()
    verzeichnis.mkdir(parents=True, exist_ok=True)
    name = datei_hash + Path(dateiname).suffix.lower()
    ziel = verzeichnis / name
    if not ziel.exists() or ziel.stat().st_size != len(inhalt):  # auch eine früher halb geschriebene ersetzen
        with tempfile.NamedTemporaryFile(dir=verzeichnis, prefix=".entsteht-", delete=False) as f:
            f.write(inhalt)
        os.chmod(f.name, 0o644)
        os.replace(f.name, ziel)  # steht erst vollständig unter ihrem Namen
    return name, datei_hash


def datei_frei(db: Session, pfad: str | None) -> Path | None:
    """Abgelegte Datei, wenn weder ein Import noch eine Pauschale noch eine Fassung der Fuhrparkrichtlinie sie noch
    verwendet (dann nach dem Commit löschbar), sonst None."""
    from app.models import Pauschale, RichtlinieFassung
    if not pfad or db.scalar(select(Import.id).where(Import.datei_pfad == pfad).limit(1)) is not None \
            or db.scalar(select(Pauschale.id).where(Pauschale.datei_pfad == pfad).limit(1)) is not None \
            or db.scalar(select(RichtlinieFassung.id).where(RichtlinieFassung.datei_pfad == pfad).limit(1)) is not None:
        return None
    return upload_verzeichnis() / pfad


# ------------------------------------------------------------------ Hochladen

def _strompreis_vorbelegung(msp: Msp | None, parser_key: str | None, ladeart: Ladeart) -> Decimal | None:
    """Strompreis für Dateien ohne Kosten (Parser liefert_kosten = False) bzw. private Importe: Vorgabe des MSP."""
    from app.parsers import PARSER
    parser = PARSER.get(parser_key or "")
    if msp is None or not (ladeart == Ladeart.privat or (parser is not None and not parser.liefert_kosten)):
        return None
    return msp.strompreis


def hochladen(db: Session, dateiname: str, inhalt: bytes) -> Import:
    if not inhalt:
        raise ImportFehler("Die Datei ist leer.")
    if fehler := schutz.zu_gross(inhalt):
        raise ImportFehler(fehler)
    if not inhalt.startswith(b"%PDF-") and not (dateiname.lower().endswith(".csv") and schutz.ist_text(inhalt)):
        raise ImportFehler("Nur PDF- und CSV-Dateien lassen sich importieren.")
    sperren(db)
    datei_hash = hashlib.sha256(inhalt).hexdigest()
    if fertig := db.scalar(select(Import).where(Import.datei_hash == datei_hash,
                                                Import.status == ImportStatus.abgeschlossen)):
        raise BereitsImportiert(f"Diese Datei wurde bereits importiert ({fertig.bezeichnung} "
                                f"vom {datum(fertig.importiert_am)}).", fertig)
    if zurueck := db.scalar(select(Import).where(Import.datei_hash == datei_hash,
                                                 Import.status == ImportStatus.zurueckgestellt)):
        raise BereitsImportiert(f"Diese Datei ist zurückgestellt (seit {datum(zurueck.zurueckgestellt_am)}).", zurueck)
    if offen := db.scalar(select(Import).where(Import.datei_hash == datei_hash,
                                               Import.status == ImportStatus.vorschau)):
        return offen  # gleiche Datei erneut hochgeladen – bestehende Vorschau weiterverwenden

    name, _ = datei_ablegen(dateiname, inhalt)
    verzeichnis = upload_verzeichnis()

    from app.services import parser_verwaltung
    parser_key = parser_verwaltung.erkennen(db, verzeichnis / name)
    msp = db.scalar(select(Msp).where(Msp.parser_key == parser_key)) if parser_key else None
    ladeart = msp.standard_ladeart if msp else Ladeart.oeffentlich
    imp = Import(dateiname=Path(dateiname).name[:300], datei_pfad=name, datei_hash=datei_hash,
                 parser_key=parser_key, msp_id=msp.id if msp else None, ladeart=ladeart,
                 strompreis_netto_kwh=_strompreis_vorbelegung(msp, parser_key, ladeart),
                 status=ImportStatus.vorschau, warnungen=[])
    db.add(imp)
    db.flush()
    return imp


# ------------------------------------------------------------------ Vorschau

@dataclass
class KartenInfo:
    kennung: str
    kennung_typ: KennungTyp
    vertragsnummer: str | None
    bezeichnung: str | None
    gast: bool
    karte: Ladekarte | None
    anzahl: int = 0
    kwh: Decimal = Decimal(0)
    kosten: Decimal = Decimal(0)
    # Vorschlag je Zuordnung: (Fahrer-ID oder None, Fahrzeug-ID oder None) → (Fahrer:in, Fahrzeug); bei einer
    # Personenkarte das Fahrzeug, das die Person am Ladetag fuhr (None = keines)
    ziele: dict = field(default_factory=dict)

    @property
    def preis(self) -> Decimal | None:
        return self.kosten / self.kwh if self.kwh else None


@dataclass
class VorgangVorschau:
    v: basis.Vorgang
    kwh: Decimal  # bei Schätzung bereits mit den Werten des Fahrzeugs
    kosten: Decimal
    karte: Ladekarte | None
    fahrzeug: Fahrzeug | None
    duplikat: bool
    fahrer: list[str] = field(default_factory=list)  # Fahrer:in(nen) am Stichtag des Ladevorgangs
    # ohne AC/DC der Rechnung: (Stromart, Quelle „cpo“/„leistung“, Begründung) aus CPO-Liste bzw. Ø-Leistung;
    # dazwischen steht die beim Importieren gewählte Vorgabe: sie geht vor „leistung“ (ADR 0038)
    stromart_auto: tuple[str, str, str] | None = None

    @property
    def preis(self) -> Decimal | None:
        return self.kosten / self.kwh if self.kwh else None


@dataclass
class GebuehrVorschau:
    g: basis.Gebuehr
    karte: Ladekarte | None
    duplikat: bool = False  # Rechnung schon importiert (z. B. als PDF, jetzt als CSV) – wird übersprungen


@dataclass
class Vorschau:
    ergebnis: basis.Ergebnis | None = None
    fehler: str | None = None
    vorgaenge: list[VorgangVorschau] = field(default_factory=list)
    gebuehren: list[GebuehrVorschau] = field(default_factory=list)
    karten: list[KartenInfo] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)

    @property
    def neue(self) -> list[VorgangVorschau]:
        return [x for x in self.vorgaenge if not x.duplikat]

    @property
    def summe_kwh(self) -> Decimal:
        return sum((x.kwh for x in self.neue), Decimal(0))

    @property
    def summe_kosten(self) -> Decimal:
        return sum((x.kosten for x in self.neue), Decimal(0))

    @property
    def neue_gebuehren(self) -> list[GebuehrVorschau]:
        return [x for x in self.gebuehren if not x.duplikat]

    @property
    def summe_gebuehren(self) -> Decimal:
        return sum((x.g.betrag_netto for x in self.neue_gebuehren), Decimal(0))

    @property
    def unbekannte_karten(self) -> list[KartenInfo]:
        return [k for k in self.karten if k.karte is None]


def _karte_finden(db: Session, msp_id: int | None, kennung: str | None, vertragsnummer: str | None):
    """Karte über die Kennung; nur ohne Kennung (z. B. Gebühr eines Vertrags) über die Vertragsnummer."""
    if msp_id is None:
        return None
    if kennung:
        return db.scalar(select(Ladekarte).where(Ladekarte.msp_id == msp_id, Ladekarte.kennung == kennung))
    if vertragsnummer:
        return db.scalar(select(Ladekarte).where(Ladekarte.msp_id == msp_id,
                                                 Ladekarte.vertragsnummer == vertragsnummer))
    return None


def _ist_duplikat(db: Session, msp_id: int | None, v: basis.Vorgang, karte: Ladekarte | None) -> bool:
    if msp_id is None:
        return False
    q = select(Ladevorgang.id).where(Ladevorgang.msp_id == msp_id)
    if v.externe_id:
        q = q.where(Ladevorgang.externe_id == v.externe_id)
    else:
        # ohne kWh: geschätzte kWh hängen vom Fahrzeug ab und können sich später ändern
        q = q.where(Ladevorgang.start == v.start, Ladevorgang.ende == v.ende)
        # mit „ignorieren“ importierte Vorgänge haben keine Karte, auch wenn sie inzwischen angelegt ist
        roh = Ladevorgang.roh_kartenkennung == v.kartenkennung
        q = q.where(or_(Ladevorgang.ladekarte_id == karte.id, and_(Ladevorgang.ladekarte_id.is_(None), roh))
                    if karte else roh)
    return db.scalar(q.limit(1)) is not None


def _frueher_importiert(db: Session, imp: Import, nummern: set[str]) -> dict[str, Import]:
    """Rechnungsnummer → früherer Import desselben MSP. Ein PDF kann mehrere Teilrechnungen enthalten (Salzburg AG:
    „60000002, 60000003“) – verglichen wird jede Nummer einzeln."""
    if not nummern or not imp.msp_id:
        return {}
    ergebnis = {}
    for frueher in db.scalars(select(Import).where(
            Import.msp_id == imp.msp_id, Import.rechnungsnummer.is_not(None),
            Import.status == ImportStatus.abgeschlossen, Import.id != imp.id).order_by(Import.id)):
        for nummer in nummern & basis.nummern(frueher.rechnungsnummer):
            ergebnis.setdefault(nummer, frueher)
    return ergebnis


def vorschau_berechnen(db: Session, imp: Import) -> Vorschau:
    from app.services import parser_verwaltung
    if imp.parser_key and imp.parser_key in PARSER and imp.parser_key not in parser_verwaltung.aktive(db):
        return Vorschau(fehler=f"Der Parser „{PARSER[imp.parser_key].name}“ ist deaktiviert (Stammdaten → MSP). "
                               f"Derzeit unterstützt: {parser_verwaltung.formate(db)}.")
    if not imp.parser_key or imp.parser_key not in PARSER:
        return Vorschau(fehler=f"Dateiformat nicht erkannt. Derzeit unterstützt: {parser_verwaltung.formate(db)}.")
    try:
        ergebnis = PARSER[imp.parser_key].parsen_datei(datei(imp), imp.dateiname)
    except basis.ParserFehler as e:
        return Vorschau(fehler=f"Die Datei konnte nicht gelesen werden: {e}")
    except Exception as e:  # z. B. falscher Parser für diese Datei
        return Vorschau(fehler=f"Die Datei passt nicht zum gewählten Parser ({type(e).__name__}: {e}).")

    vs = Vorschau(ergebnis=ergebnis, warnungen=list(ergebnis.warnungen))
    if imp.msp_id is None:
        vs.warnungen.append("Kein MSP gewählt – Karten können nicht erkannt werden.")
    preis = imp.strompreis_netto_kwh
    karten: dict[str, KartenInfo] = {}
    # (Karte, Tag) → (Fahrzeug, Fahrer:innen beim Laden, Person der Karte oder None)
    fahrzeug_cache: dict[tuple, tuple[Fahrzeug | None, list[str], Fahrer | None]] = {}
    gesehen: set[str] = set()
    ohne_preis = 0
    grundlage = schaetzgrundlage(db)
    regeln, einst = stromart.cpo_regeln(db), app_einstellungen.laden(db)
    msp = db.get(Msp, imp.msp_id) if imp.msp_id else None
    cpo_vorgabe = msp.cpo_standard if msp else None

    for v in ergebnis.vorgaenge:
        info = None
        if v.kartenkennung:
            info = karten.get(v.kartenkennung)
            if info is None:
                info = KartenInfo(kennung=v.kartenkennung, kennung_typ=v.kennung_typ,
                                  vertragsnummer=v.vertragsnummer, bezeichnung=v.kartenbezeichnung,
                                  gast=v.gastkarte, karte=_karte_finden(db, imp.msp_id, v.kartenkennung, None))
                karten[v.kartenkennung] = info
        karte = info.karte if info else None

        if v.kosten_netto is not None:
            kosten = v.kosten_netto
        elif preis is not None:
            kosten = basis.cent(v.kwh * preis)
        else:
            kosten, ohne_preis = Decimal(0), ohne_preis + 1

        tag = stichtag(v.start)
        schluessel = (karte.id if karte else None, tag)
        if schluessel not in fahrzeug_cache:
            fz = fahrzeug_fuer_karte(db, karte, tag)
            z = karten_zuordnung_am(db, karte.id, tag) if karte and not karte.ist_gastkarte else None
            fahrzeug_cache[schluessel] = (fz, [f.name for f in fahrer_beim_laden(db, karte, fz, tag)],
                                          z.fahrer if z else None)
        fahrzeug, fahrer, kartenperson = fahrzeug_cache[schluessel]
        kwh = kwh_schaetzen(v.schaetzbasis, grundlage.fuer(fahrzeug.id if fahrzeug else None)) if v.schaetzbasis else v.kwh

        duplikat = (v.externe_id in gesehen) if v.externe_id else False
        duplikat = duplikat or _ist_duplikat(db, imp.msp_id, v, karte)
        if duplikat and v.kosten_netto is not None and v.kosten_netto < 0:
            vs.warnungen.append(f"Ladevorgang vom {v.start:%d.%m.%Y %H:%M} mit {v.kosten_netto} EUR (Storno oder "
                                "Gutschrift?) hat dieselbe Kennung wie ein vorhandener und wird nicht übernommen – bitte "
                                "prüfen und den ursprünglichen Ladevorgang bei Bedarf korrigieren.")
        if v.externe_id:
            gesehen.add(v.externe_id)
        auto = None
        if not v.stromart:  # ohne die Vorgabe: die wird erst beim Importieren gewählt
            betreiber = evse.ermitteln(imp.parser_key, v.ladepunkt, v.rohdaten).betreiber_id or cpo_vorgabe
            auto = stromart.bestimmen(betreiber, stromart.leistung_kw(v.kwh, v.kwh_geschaetzt, v.start, v.ende),
                                      regeln, einst)
        vs.vorgaenge.append(VorgangVorschau(v=v, kwh=kwh, kosten=kosten, karte=karte, fahrzeug=fahrzeug,
                                            duplikat=duplikat, fahrer=fahrer, stromart_auto=auto))
        if info and not duplikat:
            info.anzahl += 1
            info.kwh += kwh
            info.kosten += kosten
            if fahrzeug or kartenperson:
                info.ziele[(kartenperson.id if kartenperson else None, fahrzeug.id if fahrzeug else None)] = \
                    (kartenperson, fahrzeug)

    r = ergebnis.rechnung
    nummern = basis.nummern(r.nummer)
    frueher = _frueher_importiert(db, imp, nummern | {g.rechnung for g in ergebnis.gebuehren if g.rechnung})
    for g in ergebnis.gebuehren:
        if g.kartenkennung and g.kartenkennung not in karten:
            # Karte nur mit Gebühr (z. B. Grundgebühr ohne Ladevorgang) – ebenfalls zum Anlegen anbieten
            karten[g.kartenkennung] = KartenInfo(
                kennung=g.kartenkennung, kennung_typ=g.kennung_typ, vertragsnummer=g.vertragsnummer,
                bezeichnung=g.kartenbezeichnung, gast=False,
                karte=_karte_finden(db, imp.msp_id, g.kartenkennung, None))
        karte = (karten[g.kartenkennung].karte if g.kartenkennung
                 else _karte_finden(db, imp.msp_id, None, g.vertragsnummer))
        vs.gebuehren.append(GebuehrVorschau(g=g, karte=karte, duplikat=bool(frueher.keys() & ({g.rechnung} if g.rechnung else nummern))))
    vs.karten = sorted(karten.values(), key=lambda k: (k.karte is not None, k.kennung.lower()))

    # ---------------------------------------------------------------- Plausibilität
    if ohne_preis:
        vs.warnungen.append(f"{anzahl_text(ohne_preis, 'Vorgang')} ohne Kosten – bitte Strompreis angeben.")
    if duplikate := sum(1 for x in vs.vorgaenge if x.duplikat):
        vs.warnungen.append(f"{anzahl_text(duplikate, 'Vorgang')} {wurde(duplikate)} bereits importiert und {'wird' if duplikate == 1 else 'werden'} übersprungen.")
    if r.summe_netto is not None:  # alle Positionen der Datei, auch bereits importierte
        positionen = sum((x.kosten for x in vs.vorgaenge), Decimal(0)) + \
            sum((x.g.betrag_netto for x in vs.gebuehren), Decimal(0))
        if abs(positionen - r.summe_netto) > Decimal("0.01"):
            vs.warnungen.append(f"Summe der Positionen {positionen} € ≠ Rechnungssumme netto {r.summe_netto} €.")
    for nummer, alt in sorted(frueher.items()):
        vs.warnungen.append(f"Rechnung {nummer} wurde bereits mit der Datei {alt.dateiname} importiert (andere "
                            "Datei, z. B. PDF statt CSV): ihre Gebühren werden übersprungen, Ladevorgänge nur "
                            "übernommen, soweit sie noch fehlen.")
    return vs


# ------------------------------------------------------------------ Bestätigen

@dataclass
class KartenEntscheidung:
    anlegen: bool = True
    bezeichnung: str | None = None
    gast: bool = False


def bestaetigen(db: Session, imp: Import, entscheidungen: dict[str, KartenEntscheidung],
                stromart_vorgabe: str | None = None, stromart_je_vorgang: dict[int, str] | None = None) -> Vorschau:
    """Wie `_bestaetigen`; im Änderungsprotokoll ein Sammeleintrag für den Import (neue Ladekarten einzeln, mit dem
    Import als Zusammenhang; neue Ladeorte nur gezählt)."""
    with protokoll.kontext(db, f"Import {imp.dateiname}"), protokoll.still(db, Ladeort):
        vs = _bestaetigen(db, imp, entscheidungen, stromart_vorgabe, stromart_je_vorgang)
    msp = db.get(Msp, imp.msp_id)
    felder = {"MSP": [None, msp.name if msp else None], "Ladevorgänge": [None, str(len(vs.neue))],
              "Gebühren": [None, str(len(vs.neue_gebuehren))]}
    if imp.rechnungsnummer:
        felder["Rechnung"] = [None, imp.rechnungsnummer]
    if imp.rechnungssumme_netto is not None:
        felder["Summe netto"] = [None, geld(imp.rechnungssumme_netto)]
    protokoll.eintragen(db, "importiert", "import", imp.dateiname, imp.id, felder)
    return vs


def _bestaetigen(db: Session, imp: Import, entscheidungen: dict[str, KartenEntscheidung],
                 stromart_vorgabe: str | None = None, stromart_je_vorgang: dict[int, str] | None = None) -> Vorschau:
    """Schreibt den Import. `entscheidungen`: je unbekannter Kartenkennung anlegen oder ignorieren.
    `stromart_vorgabe`: AC/DC für Vorgänge, deren Rechnung keine Stromart angibt und die nicht in der
    CPO-Liste stehen; ohne Vorgabe zählt die Ø-Leistung (vorbelegt mit der Vorgabe des MSP; services/stromart.py). `stromart_je_vorgang`: in der
    Vorschau je Vorgang gewählt (Index in `vs.vorgaenge` → AC | DC | keine); weicht die Wahl ab, gilt sie als manuell."""
    if imp.status != ImportStatus.vorschau:
        raise ImportFehler("Dieser Import ist bereits abgeschlossen.")
    if imp.msp_id is None:
        raise ImportFehler("Bitte einen MSP wählen.")
    if db.scalar(select(Import.id).where(Import.datei_hash == imp.datei_hash,
                                         Import.status == ImportStatus.abgeschlossen)):
        raise ImportFehler("Diese Datei wurde inzwischen bereits importiert.")
    vs = vorschau_berechnen(db, imp)
    if vs.fehler:
        raise ImportFehler(vs.fehler)
    if imp.strompreis_netto_kwh is None and any(x.v.kosten_netto is None for x in vs.vorgaenge):
        raise ImportFehler("Bitte einen Strompreis angeben – die Datei enthält keine Kosten.")

    for info in vs.unbekannte_karten:
        e = entscheidungen.get(info.kennung, KartenEntscheidung(gast=info.gast))
        if e.anlegen:
            info.karte = Ladekarte(msp_id=imp.msp_id, kennung=info.kennung, kennung_typ=info.kennung_typ,
                                   vertragsnummer=info.vertragsnummer,
                                   bezeichnung=(e.bezeichnung or info.bezeichnung or "")[:200] or None,
                                   ist_gastkarte=e.gast)
            db.add(info.karte)
    db.flush()
    karten = {info.kennung: info.karte for info in vs.karten}
    grundlage = schaetzgrundlage(db)  # nach dem Commit wird mit den neuen Daten ohnehin neu geschätzt
    ladeorte: dict = {}
    msp = db.get(Msp, imp.msp_id)
    cpo_vorgabe = msp.cpo_standard if msp else None  # für Vorgänge, deren Datei keinen CPO liefert

    for i, x in enumerate(vs.vorgaenge):
        if x.duplikat:
            continue
        v = x.v
        karte = karten.get(v.kartenkennung) if v.kartenkennung else None
        fahrzeug = fahrzeug_fuer_karte(db, karte, stichtag(v.start))
        kwh = kwh_schaetzen(v.schaetzbasis, grundlage.fuer(fahrzeug.id if fahrzeug else None)) if v.schaetzbasis else v.kwh
        ort = evse.ermitteln(imp.parser_key, v.ladepunkt, v.rohdaten)
        rohdaten = v.rohdaten
        if v.stromart:
            art, quelle = v.stromart, "rechnung"
        elif stromart_vorgabe and not (x.stromart_auto and x.stromart_auto[1] == "cpo"):
            art, quelle = stromart_vorgabe, "vorgabe"
        else:
            art, quelle = x.stromart_auto[:2] if x.stromart_auto else (None, None)
            if stromart_vorgabe:  # merken: gilt, falls der Eintrag der CPO-Liste später wegfällt
                rohdaten = {**(rohdaten or {}), "stromart_vorgabe": stromart_vorgabe}
        if (wahl := (stromart_je_vorgang or {}).get(i)) and (neu := stromart.wert(wahl)) != art:
            art, quelle = neu, "manuell"  # in der Vorschau geändert; die Angabe der Rechnung bleibt in den Rohdaten
            rohdaten = {**(rohdaten or {}), "stromart_rechnung": v.stromart}
        db.add(Ladevorgang(
            import_id=imp.id, msp_id=imp.msp_id, externe_id=v.externe_id,
            ladekarte_id=karte.id if karte else None, roh_kartenkennung=v.kartenkennung,
            start=v.start, ende=v.ende, kwh=kwh, kwh_geschaetzt=v.kwh_geschaetzt, kosten_netto=x.kosten,
            standort=(v.standort or "")[:300] or None, ladepunkt=(v.ladepunkt or "")[:100] or None,
            evse_id=ort.evse_id, betreiber_id=ort.betreiber_id or cpo_vorgabe, land=ort.land,
            betreiber_quelle="rechnung" if ort.betreiber_id else "vorgabe" if cpo_vorgabe else None,
            ladeort=ladeort_fuer(db, v.standort, ort.land, ladeorte),
            ladeart=imp.ladeart, stromart=art, stromart_quelle=quelle,
            fahrzeug_id=fahrzeug.id if fahrzeug else None,
            zuordnung_quelle=ZuordnungQuelle.automatisch if fahrzeug else ZuordnungQuelle.keine,
            rohdaten=rohdaten, ust_betrag=v.ust_betrag, ust_satz=v.ust_satz, ust_land=v.ust_land))
    for x in vs.neue_gebuehren:
        g = x.g
        karte = x.karte or (karten.get(g.kartenkennung) if g.kartenkennung else None)
        db.add(Gebuehr(import_id=imp.id, ladekarte_id=karte.id if karte else None,
                       roh_kartenkennung=g.kartenkennung or g.vertragsnummer, zeitraum_von=g.zeitraum_von,
                       zeitraum_bis=g.zeitraum_bis, bezeichnung=g.bezeichnung[:300], betrag_netto=g.betrag_netto,
                       ust_betrag=g.ust_betrag, ust_satz=g.ust_satz, ust_land=g.ust_land))

    for ladeort in ladeorte.values():  # neue Ladeorte verorten (bekannte haben ihre Koordinaten schon)
        if ladeort is not None and ladeort.genauigkeit is None:
            geokodieren(db, ladeort)

    r = vs.ergebnis.rechnung
    imp.rechnungsnummer, imp.rechnungsdatum, imp.rechnungssumme_netto = r.nummer, r.datum, r.summe_netto
    imp.abrechnungszeitraum_von, imp.abrechnungszeitraum_bis = r.zeitraum_von, r.zeitraum_bis
    imp.warnungen = vs.warnungen
    imp.status = ImportStatus.abgeschlossen
    if imp.strompreis_netto_kwh is not None and imp.msp_id and (msp := db.get(Msp, imp.msp_id)) is not None:
        msp.strompreis = imp.strompreis_netto_kwh  # zuletzt verwendeter Preis = Vorbelegung beim nächsten Import
    imp.importiert_am = datetime.now(timezone.utc)
    db.flush()
    return vs


# ------------------------------------------------------------------ Löschen

def loeschen(db: Session, imp: Import) -> Path | None:
    """Löscht Import samt Vorgängen und Gebühren. Liefert die Datei, die nach dem Commit entfernt werden kann."""
    pfad = imp.datei_pfad
    if imp.status == ImportStatus.abgeschlossen:  # verworfene Vorschauen haben nichts geändert
        anzahl = db.scalar(select(func.count()).select_from(Ladevorgang).where(Ladevorgang.import_id == imp.id))
        protokoll.eintragen(db, "geloescht", "import", imp.dateiname, imp.id,
                            {"Ladevorgänge": [str(anzahl), None], "Gebühren": [str(len(imp.gebuehren)), None]})
    db.delete(imp)
    db.flush()
    return datei_frei(db, pfad)


# ------------------------------------------------------------------ Zurückstellen

def zurueckstellen(imp: Import, notiz: str = "") -> None:
    """Offene Vorschau auf die Merkliste „Zurückgestellt“ setzen (Datei bleibt, nichts wird übernommen)."""
    if imp.status != ImportStatus.vorschau:
        raise ImportFehler("Nur offene Vorschauen lassen sich zurückstellen.")
    imp.status = ImportStatus.zurueckgestellt
    imp.notiz = notiz.strip()[:300] or None
    imp.zurueckgestellt_am = datetime.now(timezone.utc)


def wieder_pruefen(imp: Import) -> None:
    """Zurückgestellte Datei wieder als offene Vorschau (z. B. weil es inzwischen einen Parser gibt)."""
    if imp.status != ImportStatus.zurueckgestellt:
        raise ImportFehler("Die Datei ist nicht zurückgestellt.")
    imp.status = ImportStatus.vorschau
    imp.notiz = imp.zurueckgestellt_am = None


# ------------------------------------------------------------------ Offene Vorschauen der Reihe nach abarbeiten

def offene_vorschauen(db: Session) -> list[int]:
    """IDs aller offenen Vorschauen in Upload-Reihenfolge."""
    return list(db.scalars(select(Import.id).where(Import.status == ImportStatus.vorschau).order_by(Import.id)))


def naechste_vorschau(db: Session, nach_id: int) -> int | None:
    """Nächste offene Vorschau nach `nach_id`; am Ende wieder von vorn, sonst None."""
    offen = [i for i in offene_vorschauen(db) if i != nach_id]
    return next((i for i in offen if i > nach_id), offen[0] if offen else None)
