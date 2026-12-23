# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Auswertungen (SPEC Abschnitt 6) für einen beliebigen Zeitraum – rein lesend.

- Ladevorgänge zählen über den Stichtag (Einstellung: Ladeende oder Ladebeginn) zum Zeitraum;
  0-kWh-Vorgänge zählen nicht als Ladevorgang, ihre Kosten aber schon.
- Gebühren zählen über den Leistungsbeginn (ohne Leistungszeitraum: Rechnungsdatum). Ihr Fahrzeug wird
  über die Zuordnung der Karte am Ende des Leistungszeitraums ermittelt (bei jeder Auswertung neu).
- Pauschalen zählen über ihren Monat (Monatserster liegt im Zeitraum), keinem Fahrzeug zugeordnet.
- Kosten sind tatsächliche Kosten (netto + nicht abziehbare USt., services/kosten.py); Pauschalen ohne USt.
- Ø €/kWh ist immer Σ Kosten / Σ kWh (gewichtet), nie ein Mittel von Mittelwerten.
- Pro Fahrer:in und Topliste: Ladevorgänge zählen für die Person, die zum Ladezeitpunkt gefahren ist
  (personengebundene Karte → deren Person, sonst Fahrer:in des Fahrzeugs; Stichtag Ladebeginn). Nur
  Ladekosten, keine Gebühren. Vorgänge mit mehreren möglichen Personen (Poolfahrzeug) zählen hier nicht.
- Pro CPO nach Fahrer:in und Ladekarte (`cpo_personen`): nur öffentliche Ladungen, nur Ladekosten; Person wie oben,
  dazu Sammelzeilen für Poolfahrzeuge (Person nicht eindeutig), Ladungen ohne ermittelbare Person und Gastkarten.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from statistics import median

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import heute
from app.formatierung import datum, monat
from app.models import (Fahrer, Fahrzeug, Gebuehr, Import, Ladeart, Ladekarte, Ladeort, Ladevorgang, Pauschale,
                        Spritpreis, ZuordnungFahrerFahrzeug)
from app.services.app_einstellungen import AppEinstellungen
from app.services.aufloesung import fahrer_beim_laden, fahrzeug_fuer_karte, stichtag, stichtag_spalte
from app.services import kosten as kosten_dienst
from app.services.zuordnung import (fahrer_von_fahrzeug_am, karten_zuordnung_am, mit_vorgeladenen_zuordnungen,
                                    ohne_dienstwagen_am)

NULL = Decimal(0)

# ------------------------------------------------------------------ Zeiträume

ARTEN = {"monat": "Monat", "quartal": "Quartal", "halbjahr": "Halbjahr", "jahr": "Jahr", "alles": "Alles", "frei": "Frei"}
MONATE_JE_ART = {"monat": 1, "quartal": 3, "halbjahr": 6, "jahr": 12}
MONATSNAMEN = ["Jänner", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
               "November", "Dezember"]
# Auswahl des Teilzeitraums je Art (Nr. → Text); "jahr" hat nur die Jahresauswahl
TEILE = {"monat": dict(enumerate(MONATSNAMEN, start=1)),
         "quartal": {n: f"Q{n}" for n in range(1, 5)},
         "halbjahr": {1: "1. Halbjahr", 2: "2. Halbjahr"}}


def _monatsende(jahr: int, mon: int) -> date:
    return (date(jahr, mon, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


@dataclass(frozen=True, order=True)
class Zeitraum:
    art: str
    von: date
    bis: date  # inklusive
    jahr: int = 0
    nr: int = 1  # Monat 1–12, Quartal 1–4, Halbjahr 1–2, Jahr 1

    @property
    def label(self) -> str:
        if self.art == "monat":
            return monat(self.von)
        if self.art == "quartal":
            return f"Q{self.nr} {self.jahr}"
        if self.art == "halbjahr":
            return f"{self.nr}. Halbjahr {self.jahr}"
        if self.art == "jahr":
            return str(self.jahr)
        if self.art == "alles":
            return f"Alles ({monat(self.von)} – {monat(self.bis)})"
        return f"{datum(self.von)} – {datum(self.bis)}"

    def verschoben(self, schritte: int) -> "Zeitraum":
        if self.art == "alles":  # kein Davor und Danach
            return self
        if self.art == "frei":
            laenge = (self.bis - self.von).days + 1
            return zeitraum_frei(self.von + timedelta(days=laenge * schritte),
                                 self.bis + timedelta(days=laenge * schritte))
        je_jahr = 12 // MONATE_JE_ART[self.art]
        index = self.jahr * je_jahr + (self.nr - 1) + schritte
        return zeitraum(self.art, index // je_jahr, index % je_jahr + 1)

    @property
    def tage_bisher(self) -> int:
        """Tage des Zeitraums bis einschließlich heute (laufende Zeiträume zählen nur die vergangenen Tage);
        0, wenn der Zeitraum noch nicht begonnen hat – Grundlage für „Ø Ladevorgänge pro Tag“."""
        return max(0, (min(self.bis, heute()) - self.von).days + 1)

    def pro_tag(self, anzahl: int) -> Decimal | None:
        return Decimal(anzahl) / self.tage_bisher if self.tage_bisher else None

    def _monatsanteile(self) -> dict[date, Decimal]:
        """Monatserster → Anteil des Monats im Zeitraum bis heute: volle Monate 1, angebrochene (laufender Monat,
        freier Zeitraum) anteilig nach Tagen."""
        ende = min(self.bis, heute())
        anteile, m = {}, self.von.replace(day=1)
        while m <= ende:
            letzter = _monatsende(m.year, m.month)
            von, bis = max(m, self.von), min(letzter, ende)
            if von <= bis:
                anteile[m] = Decimal((bis - von).days + 1) / letzter.day
            m = letzter + timedelta(days=1)
        return anteile

    @property
    def monate_bisher(self) -> Decimal:
        """Monate des Zeitraums bis heute: volle Monate zählen 1, der laufende anteilig nach vergangenen Tagen."""
        return sum(self._monatsanteile().values(), Decimal(0))

    def monate_mit_daten(self, s: "Summe") -> Decimal:
        """Monate des Zeitraums bis heute, in denen `s` Ladevorgänge hat (gewichtet wie `monate_bisher`)."""
        anteile = self._monatsanteile()
        return sum((anteile.get(m, Decimal(0)) for m in s.monate), Decimal(0))

    def nur_vollstaendige(self, je_monat: dict[date, "Summe"],
                          vollstaendig: frozenset[date] | None) -> tuple["Summe", Decimal]:
        """Summe und Monate (gewichtet wie `monate_bisher`) der Monate mit Ladungen, die laut Vollständigkeitsprüfung
        vollständig sind (ADR 0028); `vollstaendig` None = ungeprüft, alle Monate mit Ladungen zählen."""
        anteile = self._monatsanteile()
        summe, monate = Summe(), Decimal(0)
        for m, s in je_monat.items():
            if m in s.monate and m in anteile and (vollstaendig is None or m in vollstaendig):
                summe += s
                monate += anteile[m]
        return summe, monate

    def schnitt(self, s: "Summe", fahrzeuge: int = 1, monate: Decimal | None = None) -> "Schnitt | None":
        """Ø je Monat für die Kacheln; `s` und `monate` nur aus vollständigen Monaten mit Ladungen
        (`nur_vollstaendige`); mit `fahrzeuge` > 1 ist `monate` die Summe der Fahrzeugmonate."""
        if monate is None:
            monate = self.monate_mit_daten(s)
        if not monate or fahrzeuge < 1:
            return None
        je = "pro Monat und Auto" if fahrzeuge > 1 else "pro Monat"
        titel = (f"Ø über {monate.quantize(Decimal('0.1'))} Fahrzeugmonate mit Ladungen und vollständigen Daten "
                 f"({fahrzeuge} Fahrzeuge; nur Kosten der Fahrzeuge, ohne Gäste, Pauschalen und nicht zugeordnete "
                 "Ladungen)" if fahrzeuge > 1
                 else f"Ø über {monate.quantize(Decimal('0.1'))} Monate mit Ladungen und vollständigen Daten")
        return Schnitt(s.kosten / monate, s.kwh / monate, Decimal(s.anzahl) / monate, s.sprit / monate, je, titel)

    def als_parameter(self) -> dict[str, str]:
        if self.art == "alles":
            return {"art": "alles"}
        if self.art == "frei":
            return {"art": "frei", "von": self.von.isoformat(), "bis": self.bis.isoformat()}
        return {"art": self.art, "jahr": str(self.jahr), "nr": str(self.nr)}


@dataclass
class Schnitt:
    """Durchschnitt je Monat bzw. je Monat und Fahrzeug (Kacheln „Ø … pro Monat und Auto“)."""
    kosten: Decimal
    kwh: Decimal
    anzahl: Decimal
    sprit: Decimal  # Tankkosten eines Verbrenners (Schätzung „Tankkosten gespart“)
    text: str  # „pro Monat und Auto“ bzw. „pro Monat“
    titel: str  # Tooltip: worüber gemittelt wurde

    @property
    def tank_ersparnis(self) -> Decimal:
        return self.sprit - self.kosten


@dataclass
class Co2eEinsparung:
    """Grob geschätzte CO₂e-Einsparung gegenüber Verbrennern und der Kraftstoff, den diese für dieselbe Strecke
    verbrannt hätten (Kachel „CO₂e eingespart“)."""
    kg: Decimal  # CO₂e
    liter: Decimal  # nicht verbrannter Kraftstoff
    kraftstoff: str  # „Diesel“ bzw. „Benzin“ (Kraftstoff des Vergleichsfahrzeugs)


@dataclass
class TankRechnung:
    """Grobe Rechnung hinter „Tankkosten gespart“ für den Tooltip: Strecke aus den kWh, Liter und Tankkosten eines
    Verbrenners dafür, abzüglich der tatsächlichen Kosten."""
    kwh: Decimal
    verbrauch_e: Decimal  # kWh/100 km
    verbrauch_verbrenner: Decimal  # l/100 km
    sprit: Decimal  # Tankkosten des Verbrenners (Spritpreis am Tag der Ladung)
    kosten: Decimal  # tatsächliche Kosten

    @property
    def km(self) -> Decimal:
        return self.kwh / self.verbrauch_e * 100

    @property
    def liter(self) -> Decimal:
        return self.km * self.verbrauch_verbrenner / 100

    @property
    def literpreis(self) -> Decimal | None:
        """Ø Spritpreis je Liter (gewichtet nach Litern), None ohne Liter."""
        return self.sprit / self.liter if self.liter else None

    @property
    def ersparnis(self) -> Decimal:
        return self.sprit - self.kosten


def zeitraum(art: str, jahr: int, nr: int = 1) -> Zeitraum:
    n = MONATE_JE_ART[art]
    erster = (nr - 1) * n + 1
    return Zeitraum(art, date(jahr, erster, 1), _monatsende(jahr, erster + n - 1), jahr, nr)


def zeitraum_frei(von: date, bis: date) -> Zeitraum:
    if bis < von:
        von, bis = bis, von
    return Zeitraum("frei", von, bis, von.year, 1)


def zeitraum_mit(tag: date, art: str) -> Zeitraum:
    """Zeitraum der gegebenen Art, der den Tag enthält."""
    if art == "frei":
        art = "monat"
    return zeitraum(art, tag.year, (tag.month - 1) // MONATE_JE_ART[art] + 1)


def vormonat(tag: date | None = None) -> Zeitraum:
    return zeitraum_mit((tag or heute()).replace(day=1) - timedelta(days=1), "monat")


def art_wechseln(z: Zeitraum, art: str, standard: Zeitraum) -> Zeitraum:
    """Zeitraum der neuen Art beim Umschalten (z. B. Jahr → Monat): enthält der bisherige Zeitraum den
    Standardmonat (Vormonat), der Zeitraum mit diesem; liegt er davor, mit seinem letzten Tag; danach mit dem ersten."""
    if z.von <= standard.von <= z.bis:
        tag = standard.von
    elif z.bis < standard.von:
        tag = z.bis
    else:
        tag = z.von
    return zeitraum_mit(tag, art)


def zeitraum_alles(db: Session) -> Zeitraum:
    """„Alles“: vom Monat der ersten bis zum Monat der letzten Ladung (Stichtag Ladebeginn);
    ohne Ladevorgänge der Vormonat."""
    spalte = stichtag_spalte()
    erstes, letztes = db.execute(select(func.min(spalte), func.max(spalte))).one()
    if erstes is None:
        v = vormonat()
        return Zeitraum("alles", v.von, v.bis, v.jahr, 1)
    return Zeitraum("alles", erstes.date().replace(day=1), _monatsende(letztes.year, letztes.month), erstes.year, 1)


def datenjahre(db: Session, z: Zeitraum) -> list[int]:
    """Jahre für die Auswahl: vom ersten Ladevorgang bis heute (und jedenfalls das gewählte Jahr)."""
    erstes = db.scalar(select(func.min(Ladevorgang.start)))  # Stichtag Ladebeginn (ADR 0008), Index
    von = min(erstes.year if erstes else heute().year, z.jahr)
    return list(range(max(heute().year, z.jahr), von - 1, -1))


def zeitraum_aus_parametern(art: str, jahr: str, nr: str, von: str, bis: str, standard: Zeitraum,
                            db: Session | None = None) -> Zeitraum:
    """Zeitraum aus URL-Parametern; ungültige Angaben ergeben den Standardzeitraum. „alles“ braucht `db`."""
    if art == "alles" and db is not None:
        return zeitraum_alles(db)
    try:
        if art == "frei":
            return zeitraum_frei(date.fromisoformat(von), date.fromisoformat(bis))
        if art in MONATE_JE_ART:
            if not jahr and not nr:  # nichts gewählt (z. B. Aufruf ohne Parameter): Standardzeitraum
                return standard if art == standard.art else zeitraum_mit(standard.von, art)
            j = int(jahr) if jahr else standard.jahr
            if art == "jahr":
                return zeitraum("jahr", j, 1)
            n = int(nr) if nr else 1
            if 1 <= n <= 12 // MONATE_JE_ART[art]:
                return zeitraum(art, j, n)
            return zeitraum_mit(standard.von.replace(year=j), art)
    except ValueError:
        pass
    return standard


# ------------------------------------------------------------------ Summen

def _preis(kosten: Decimal, kwh: Decimal) -> Decimal | None:
    return kosten / kwh if kwh else None


def _anteil(teil: Decimal, ganzes: Decimal) -> Decimal | None:
    return teil / ganzes if ganzes else None


@dataclass
class Summe:
    anzahl: int = 0  # Ladevorgänge mit kWh > 0
    kwh: Decimal = NULL
    kwh_geschaetzt: Decimal = NULL
    kosten: Decimal = NULL  # inklusive Gebühren und Pauschalen
    gebuehren: Decimal = NULL
    kwh_oeffentlich: Decimal = NULL
    kosten_oeffentlich: Decimal = NULL
    kwh_privat: Decimal = NULL
    kosten_privat: Decimal = NULL
    kosten_geschaetzt: Decimal = NULL  # geschätzte USt. in den Kosten (Rechnung ohne USt.-Angabe), für „≈“
    sprit: Decimal = NULL  # Tankkosten eines Verbrenners für dieselbe Strecke (Spritpreis am Tag der Ladung)
    monate: frozenset[date] = frozenset()  # Monatserste mit Ladevorgängen (Stichtag Ladebeginn), für Ø pro Monat

    def _verbuchen(self, kwh: Decimal, kosten: Decimal, ladeart: Ladeart) -> None:
        self.kwh += kwh
        self.kosten += kosten
        if ladeart == Ladeart.privat:
            self.kwh_privat += kwh
            self.kosten_privat += kosten
        else:
            self.kwh_oeffentlich += kwh
            self.kosten_oeffentlich += kosten

    def vorgang(self, kwh: Decimal, kosten: Decimal, ladeart: Ladeart, geschaetzt: bool,
                kosten_geschaetzt: Decimal = NULL, sprit: Decimal = NULL, monat: date | None = None) -> None:
        if kwh > 0:
            self.anzahl += 1
            if monat is not None:
                self.monate |= {monat}
        if geschaetzt:
            self.kwh_geschaetzt += kwh
        self.kosten_geschaetzt += kosten_geschaetzt
        self.sprit += sprit
        self._verbuchen(kwh, kosten, ladeart)

    def gebuehr(self, betrag: Decimal, ladeart: Ladeart, kosten_geschaetzt: Decimal = NULL) -> None:
        self.gebuehren += betrag
        self.kosten_geschaetzt += kosten_geschaetzt
        self._verbuchen(NULL, betrag, ladeart)

    def pauschale(self, kwh: Decimal, betrag: Decimal, ladeart: Ladeart, sprit: Decimal = NULL,
                  anzahl: int | None = None) -> None:
        self.anzahl += anzahl or 0  # freiwillige Angabe; ohne sie zählt die Pauschale nicht als Ladevorgang
        self.sprit += sprit
        self._verbuchen(kwh, betrag, ladeart)

    def __add__(self, other: "Summe") -> "Summe":
        return Summe(**{f: (getattr(self, f) | getattr(other, f)) if f == "monate" else getattr(self, f) + getattr(other, f)
                        for f in self.__dataclass_fields__})

    @property
    def leer(self) -> bool:
        return not self.kwh and not self.kosten and not self.anzahl

    @property
    def preis(self) -> Decimal | None:
        return _preis(self.kosten, self.kwh)

    @property
    def preis_oeffentlich(self) -> Decimal | None:
        return _preis(self.kosten_oeffentlich, self.kwh_oeffentlich)

    @property
    def preis_privat(self) -> Decimal | None:
        return _preis(self.kosten_privat, self.kwh_privat)

    @property
    def anteil_oeffentlich_kwh(self) -> Decimal | None:
        return _anteil(self.kwh_oeffentlich, self.kwh)

    @property
    def anteil_oeffentlich_kosten(self) -> Decimal | None:
        return _anteil(self.kosten_oeffentlich, self.kosten)

    @property
    def anteil_geschaetzt(self) -> Decimal | None:
        return _anteil(self.kwh_geschaetzt, self.kwh)


# ------------------------------------------------------------------ Ergebnis

@dataclass
class FahrzeugZeile:
    fahrzeug: Fahrzeug
    summe: Summe = field(default_factory=Summe)
    msp: dict[str, Summe] = field(default_factory=lambda: defaultdict(Summe))
    standorte: dict[str, Summe] = field(default_factory=lambda: defaultdict(Summe))
    fahrer_im_zeitraum: list[str] = field(default_factory=list)
    fahrer_aktuell: list[str] = field(default_factory=list)
    je_monat: dict[date, Summe] = field(default_factory=lambda: defaultdict(Summe))  # für Ø pro Monat (ADR 0028)


@dataclass
class FahrerZeile:
    """Ladevorgänge einer Person (nur Ladekosten, ohne Gebühren)."""
    fahrer: Fahrer
    summe: Summe = field(default_factory=Summe)
    summe_oeffentlich: Summe = field(default_factory=Summe)  # nur öffentliche Ladungen (zweite Topliste)
    fahrzeuge: dict[str, Summe] = field(default_factory=lambda: defaultdict(Summe))  # Kennzeichen → Summe
    msp: dict[str, Summe] = field(default_factory=lambda: defaultdict(Summe))
    standorte: dict[str, Summe] = field(default_factory=lambda: defaultdict(Summe))
    karten: dict[str, Summe] = field(default_factory=dict)  # „MSP · persönlich / Kennzeichen“ → Summe (am Ende gefüllt)
    karten_roh: dict = field(default_factory=lambda: defaultdict(Summe))  # Ladekarte (oder None) → Summe
    cpo: dict[str, Summe] = field(default_factory=lambda: defaultdict(Summe))  # nur öffentliche Ladungen
    je_monat: dict[date, Summe] = field(default_factory=lambda: defaultdict(Summe))  # für Ø pro Monat (ADR 0028)


@dataclass
class KartenZeile:
    """Nutzung einer Ladekarte im Zeitraum (Kosten inkl. kartenbezogener Gebühren)."""
    karte: Ladekarte
    summe: Summe = field(default_factory=Summe)
    zugeordnet: str = "–"  # Zuordnung am Ende des Zeitraums (bzw. heute)


# Sparpotenzial (services/sparpotenzial.py, ADR 0029): ein MSP taugt bei einem CPO und einer Stromart nur mit
# mindestens so vielen kWh als Preisvergleich
SPAR_MINDEST_KWH = Decimal(20)
STROMARTEN_VERGLEICH = {"AC": "AC", "DC": "DC", None: "ohne Angabe"}


@dataclass
class Rohladung:
    """Öffentliche Ladung mit kWh für das Sparpotenzial (services/sparpotenzial.py) – ohne Gastkarten."""
    tag: date  # Stichtag (Ladebeginn)
    art: str  # „person“, „pool“ (Person nicht eindeutig) oder „ohne“ (Person nicht ermittelbar)
    fahrer: Fahrer | None
    fahrzeug: Fahrzeug | None
    karte: Ladekarte | None
    msp: str
    msp_id: int
    cpo: str | None
    stromart: str | None  # AC | DC | None
    kwh: Decimal
    kosten: Decimal


@dataclass
class CpoPerson:
    """Öffentliche Ladungen einer Person (oder Sammelzeile) bei einem CPO, aufgeteilt nach Ladekarte."""
    name: str
    art: str = "person"  # „person“, oder Sammelzeile: „pool“, „ohne“, „gaeste“
    fahrer: Fahrer | None = None
    summe: Summe = field(default_factory=Summe)
    karten: dict[int | None, tuple[Ladekarte | None, Summe]] = field(default_factory=dict)

    @property
    def schluessel(self) -> int | str:
        """Wie im Sparpotenzial (services/sparpotenzial.py): Personen-ID, sonst die Art der Sammelzeile."""
        return self.fahrer.id if self.fahrer else self.art

    def buchen(self, karte: Ladekarte | None, werte: tuple) -> None:
        self.summe.vorgang(*werte)
        self.karten.setdefault(karte.id if karte else None, (karte, Summe()))[1].vorgang(*werte)

    @property
    def karten_liste(self) -> list[tuple[Ladekarte | None, Summe]]:
        """Karten nach Kosten, teuerste zuerst."""
        return sorted(self.karten.values(), key=lambda e: (-e[1].kosten, -e[1].kwh))



@dataclass
class CpoDetail:
    """Öffentliche Ladungen bei einem CPO: Personen (höchste Kosten zuerst, Sammelzeilen am Ende) und MSP."""
    code: str | None
    personen: list[CpoPerson] = field(default_factory=list)
    msp: list[tuple[str, Summe]] = field(default_factory=list)  # günstigster Ø €/kWh zuerst
    # je Stromart (AC, DC, None): MSP mit Summe, günstigster zuerst; Maßstab = günstigster mit Mindestmenge
    msp_stromart: dict[str | None, list[tuple[str, Summe]]] = field(default_factory=dict)
    massstab: dict[str | None, tuple[str, Decimal]] = field(default_factory=dict)

    def massstab_berechnen(self) -> None:
        for art, liste in self.msp_stromart.items():
            kandidaten = [(name, s.preis) for name, s in liste if s.preis is not None and s.kwh >= SPAR_MINDEST_KWH]
            if kandidaten:
                self.massstab[art] = min(kandidaten, key=lambda e: e[1])

    def preise(self, stromart: str | None) -> dict[str, Decimal]:
        """MSP → Ø €/kWh dieser Stromart, nur mit Mindestmenge (Preisvergleich fürs Sparpotenzial)."""
        return {name: s.preis for name, s in self.msp_stromart.get(stromart, ())
                if s.preis is not None and s.kwh >= SPAR_MINDEST_KWH}

    @property
    def summe(self) -> Summe:
        return sum((p.summe for p in self.personen), Summe())

    @property
    def nur_personen(self) -> list[CpoPerson]:
        return [p for p in self.personen if p.art == "person"]


@dataclass
class TopEintrag:
    fahrer: Fahrer
    kwh: Decimal
    kosten: Decimal
    preis: Decimal
    score: Decimal
    anteil_geschaetzt: Decimal | None


@dataclass
class Topliste:
    guenstigste: list[TopEintrag]
    teuerste: list[TopEintrag]
    p_flotte: Decimal | None  # Ø €/kWh aller Fahrer:innen im Zeitraum
    m: Decimal | None
    m_aus_einstellung: bool
    mindestmenge: Decimal
    teilnehmer: int
    nicht_eindeutig: Summe = field(default_factory=Summe)  # Poolfahrzeug mit mehreren Fahrer:innen
    rangfolge: list[TopEintrag] = field(default_factory=list)  # alle Teilnehmenden, günstigster Score zuerst

    def rang(self, fahrer_id: int) -> int | None:
        """Platz der Person (1 = günstigste); None, wenn sie nicht teilnimmt (unter der Mindestmenge)."""
        return next((i for i, e in enumerate(self.rangfolge, start=1) if e.fahrer.id == fahrer_id), None)


@dataclass
class Monatsteil:
    """Was die Monatsdiagramme (services/diagramme.je_monat) je Monat brauchen – im selben Durchlauf wie die
    Gesamtauswertung gebucht, statt je Monat eine eigene Auswertung zu rechnen. Gleiche Werte und Reihenfolgen wie
    `Auswertung.fahrer`, `.msp` und `.cpo` einer Auswertung nur dieses Monats."""
    zeitraum: Zeitraum
    fahrer: list["FahrerZeile"] = field(default_factory=list)
    msp: list[tuple[str, "Summe"]] = field(default_factory=list)
    cpo: list[tuple[str | None, "Summe"]] = field(default_factory=list)


@dataclass
class Auswertung:
    zeitraum: Zeitraum
    fahrzeuge: list[FahrzeugZeile]
    msp: list[tuple[str, Summe]]
    fahrzeuge_summe: Summe
    nicht_zugeordnet: Summe  # Ladevorgänge ohne Fahrzeug (ohne Gäste)
    gaeste: Summe  # Ladevorgänge und Gebühren von Gastkarten
    gebuehren_nicht_zuordenbar: Summe
    pauschalen: Summe
    topliste: Topliste
    topliste_oeffentlich: Topliste | None = None  # wie `topliste`, aber nur öffentliche Ladungen
    fahrer: list[FahrerZeile] = field(default_factory=list)
    fahrer_nicht_eindeutig: Summe = field(default_factory=Summe)
    karten: list[KartenZeile] = field(default_factory=list)  # meist genutzte zuerst
    laender: list[tuple[str | None, Summe]] = field(default_factory=list)  # nur Ladevorgänge, meiste kWh zuerst
    cpo: list[tuple[str | None, Summe]] = field(default_factory=list)  # Betreiber-ID (z. B. „AT*MER“), wie laender
    # nur öffentliche Ladevorgänge mit Ladeort, häufigste zuerst (wie die Liste neben der Karte im Dashboard)
    ladeorte: list[tuple[Ladeort, Summe]] = field(default_factory=list)
    cpo_personen: dict[str | None, CpoDetail] = field(default_factory=dict)  # nur öffentlich, siehe Moduldoku
    oeffentliche_ladungen: list[Rohladung] = field(default_factory=list)  # nur mit Personen, fürs Sparpotenzial
    karten_anzeige: dict = field(default_factory=dict)  # Karten-ID → kartenanzeige.Anzeige (nur mit Personen)
    # Ladevorgänge ohne Fahrzeug von Personen „ohne Dienstwagen“ (begründet, keine Aufgabe); nicht in nicht_zugeordnet
    ohne_dienstwagen: Summe = field(default_factory=Summe)
    # je Monatserstem (nur mit Personen und bei ganzen Monaten, sonst None): Werte für die Monatsdiagramme
    monatsteile: dict[date, Monatsteil] | None = None
    # grob geschätzte CO₂e-Einsparung gegenüber Verbrennern in kg je kWh (Einstellungen); None = aus
    co2e_je_kwh: Decimal | None = None
    # Vollständigkeitsprüfung des Zeitraums (nur mit Personen, sonst None) und ihre vollständigen Monate (Status „ok“)
    vollstaendigkeit: object | None = None

    @property
    def vollstaendige_monate(self) -> frozenset[date] | None:
        if self.vollstaendigkeit is None:
            return None
        return frozenset(m.monat for m in self.vollstaendigkeit.monate if m.status == "ok")

    def co2e_ersparnis(self, s: "Summe") -> Decimal | None:
        """Geschätzte CO₂e-Einsparung in kg für die kWh der Summe; None, wenn ausgeschaltet."""
        return s.kwh * self.co2e_je_kwh if self.co2e_je_kwh is not None else None

    sprit_art: str = "diesel"  # Kraftstoff des Vergleichsfahrzeugs (Einstellungen): diesel | euro95

    def co2e(self, s: "Summe") -> Co2eEinsparung | None:
        """CO₂e-Einsparung samt nicht verbranntem Kraftstoff (Liter eines Verbrenners für dieselbe Strecke: kWh ÷
        Verbrauch E-PKW × Verbrauch Verbrenner); None, wenn ausgeschaltet."""
        kg = self.co2e_ersparnis(s)
        if kg is None:
            return None
        return Co2eEinsparung(kg, s.kwh / self.verbrauch_e * self.verbrauch_verbrenner,
                              "Benzin" if self.sprit_art == "euro95" else "Diesel")

    tank: bool = False  # gesparte Tankkosten eingeschaltet (Einstellungen) und Spritpreise vorhanden

    def tank_ersparnis(self, s: "Summe") -> Decimal | None:
        """Geschätzte Ersparnis: Tankkosten eines Verbrenners für dieselbe Strecke (Spritpreis am Tag der Ladung)
        minus die tatsächlichen Kosten (inklusive Gebühren und Pauschalen der Summe); None, wenn ausgeschaltet."""
        return s.sprit - s.kosten if self.tank else None

    verbrauch_e: Decimal = Decimal(20)  # kWh/100 km (Einstellungen), für die Rechnung im Tooltip
    verbrauch_verbrenner: Decimal = Decimal("7.4")  # l/100 km

    def tank_rechnung(self, s: "Summe") -> TankRechnung | None:
        """Rechnung hinter tank_ersparnis (Tooltip der Kachel); None, wenn ausgeschaltet."""
        if not self.tank:
            return None
        return TankRechnung(s.kwh, self.verbrauch_e, self.verbrauch_verbrenner, s.sprit, s.kosten)

    def karte(self, karte):
        """Anzeige (Person/Fahrzeug + MSP) einer Karte im Zeitraum, None ohne Karte."""
        return self.karten_anzeige.get(karte.id) if karte is not None else None

    def karten_meist_genutzt(self, anzahl: int = 10) -> list[KartenZeile]:
        return [k for k in self.karten if k.summe.anzahl > 0][:anzahl]

    def karten_wenigst_genutzt(self, anzahl: int = 10) -> list[KartenZeile]:
        """Am wenigsten genutzte zuerst (auch ungenutzte); ohne Überschneidung mit den meist genutzten."""
        meist = {id(k) for k in self.karten_meist_genutzt(anzahl)}
        return [k for k in reversed(self.karten) if id(k) not in meist][:anzahl]

    @property
    def karten_ungenutzt(self) -> list[KartenZeile]:
        return [k for k in self.karten if k.summe.anzahl == 0]

    @property
    def gesamt(self) -> Summe:
        return (self.fahrzeuge_summe + self.nicht_zugeordnet + self.ohne_dienstwagen + self.gaeste
                + self.gebuehren_nicht_zuordenbar + self.pauschalen)

    def fahrzeug(self, fahrzeug_id: int) -> FahrzeugZeile | None:
        return next((z for z in self.fahrzeuge if z.fahrzeug.id == fahrzeug_id), None)

    def fahrer_zeile(self, fahrer_id: int) -> FahrerZeile | None:
        return next((z for z in self.fahrer if z.fahrer.id == fahrer_id), None)

    @property
    def schnitt_je_auto(self) -> Schnitt | None:
        """Kosten, kWh und Ladevorgänge der Fahrzeuge je Monat und Fahrzeug – nur Monate mit Ladungen, die laut
        Vollständigkeitsprüfung vollständig sind (ADR 0024, 0025)."""
        vollstaendig = self.vollstaendige_monate
        teile = [self.zeitraum.nur_vollstaendige(z.je_monat, vollstaendig) for z in self.fahrzeuge]
        teile = [(s, n) for s, n in teile if n and s.anzahl > 0]
        if not teile:
            return None
        return self.zeitraum.schnitt(sum((s for s, _ in teile), Summe()), len(teile),
                                     sum((n for _, n in teile), Decimal(0)))

    def schnitt(self, zeile: "FahrzeugZeile | FahrerZeile") -> Schnitt | None:
        """Ø pro Monat eines Fahrzeugs bzw. einer Person (nur vollständige Monate mit Ladungen)."""
        s, n = self.zeitraum.nur_vollstaendige(zeile.je_monat, self.vollstaendige_monate)
        return self.zeitraum.schnitt(s, monate=n)

    @property
    def fahrer_summe(self) -> Summe:
        return sum((z.summe for z in self.fahrer), Summe())


def topliste_berechnen(zeilen: list[FahrerZeile], m_einstellung: Decimal | None,
                       mindestmenge: Decimal, anzahl: int = 3, nur_oeffentlich: bool = False) -> Topliste:
    """Bayesscher Preis je Fahrer:in: score = (Kosten + m × P_Schnitt) / (kWh + m) (SPEC 6, Topliste).

    `nur_oeffentlich`: nur öffentliche Ladungen bewerten (Schnitt, Median und Mindestmenge ebenfalls).
    """
    def summe(z: FahrerZeile) -> Summe:
        return z.summe_oeffentlich if nur_oeffentlich else z.summe

    kwh_summe = sum((summe(z).kwh for z in zeilen), NULL)
    p_flotte = _preis(sum((summe(z).kosten for z in zeilen), NULL), kwh_summe)
    kwh_werte = [summe(z).kwh for z in zeilen if summe(z).kwh > 0]
    m = m_einstellung if m_einstellung is not None else (Decimal(median(kwh_werte)) if kwh_werte else None)
    leer = Topliste([], [], p_flotte, m, m_einstellung is not None, mindestmenge, 0)
    if p_flotte is None or m is None:
        return leer
    eintraege = []
    for z in zeilen:
        s = summe(z)
        if s.kwh < mindestmenge or s.kwh <= 0:
            continue
        score = (s.kosten + m * p_flotte) / (s.kwh + m) if s.kwh + m else s.preis
        eintraege.append(TopEintrag(z.fahrer, s.kwh, s.kosten, s.preis, score, s.anteil_geschaetzt))
    eintraege.sort(key=lambda e: (e.score, e.fahrer.name))
    guenstigste = eintraege[:anzahl]
    teuerste = sorted(eintraege[anzahl:], key=lambda e: (-e.score, e.fahrer.name))[:anzahl]
    return Topliste(guenstigste, teuerste, p_flotte, m, m_einstellung is not None, mindestmenge, len(eintraege),
                    rangfolge=eintraege)


def zeitbedingung(spalte, z: Zeitraum):
    return and_(spalte >= datetime.combine(z.von, datetime.min.time()),
                spalte < datetime.combine(z.bis + timedelta(days=1), datetime.min.time()))


def gebuehr_stichtag(g: Gebuehr) -> date | None:
    """Zeitraum-Zuordnung einer Gebühr: Leistungsbeginn, sonst Rechnungsdatum bzw. Abrechnungszeitraum."""
    imp = g.import_
    return (g.zeitraum_von or g.zeitraum_bis or imp.rechnungsdatum or imp.abrechnungszeitraum_von
            or (imp.importiert_am.date() if imp.importiert_am else None))


def tankkosten_rechner(db: Session, einst: AppEinstellungen):
    """Funktion (kWh, Tag) → Tankkosten eines Verbrenners für dieselbe Strecke mit dem Spritpreis dieses Tages (vor
    dem ersten Eintrag: der früheste); None, wenn ausgeschaltet oder kein Spritpreis eingetragen ist."""
    from bisect import bisect_right
    preise = db.execute(select(Spritpreis.gueltig_ab, Spritpreis.preis).order_by(Spritpreis.gueltig_ab)).all()
    liter = einst.liter_je_kwh
    if not einst.feature_tank or not preise or liter is None:
        return None
    tage = [ab for ab, _ in preise]

    def rechnen(kwh: Decimal, tag: date) -> Decimal:
        i = bisect_right(tage, tag)
        return kwh * liter * preise[i - 1 if i else 0][1]
    return rechnen


class _Rechner:
    """Bucht die Quellen einer Auswertung nacheinander (Ladevorgänge, Gebühren, Pauschalen) und stellt das Ergebnis
    zusammen; ein Objekt je Aufruf von `auswerten`."""
    SAMMEL = {"pool": "Poolfahrzeug (Person nicht eindeutig)", "ohne": "ohne Fahrer:in", "gaeste": "Gäste"}

    def __init__(self, db: Session, z: Zeitraum, einst: AppEinstellungen, mit_personen: bool) -> None:
        self.db, self.z, self.einst, self.mit_personen = db, z, einst, mit_personen
        self.k = kosten_dienst.kontext(db)  # tatsächliche Kosten (services/kosten.py)
        self.sprit = tankkosten_rechner(db, einst)
        self.zeilen: dict[int, FahrzeugZeile] = {}
        self.personen: dict[int, FahrerZeile] = {}
        self.personen_cache: dict[tuple, list[Fahrer]] = {}
        self.msp: dict[str, Summe] = defaultdict(Summe)
        self.laender: dict[str | None, Summe] = defaultdict(Summe)
        self.cpo: dict[str | None, Summe] = defaultdict(Summe)
        self.ladeorte: dict[int, tuple[Ladeort, Summe]] = {}
        self.nicht_zugeordnet, self.gaeste, self.gebuehren_ohne = Summe(), Summe(), Summe()
        self.pauschalen = Summe()
        self.ohne_dienstwagen = Summe()
        self.nicht_eindeutig, self.nicht_eindeutig_oeffentlich = Summe(), Summe()
        self.karten_nutzung: dict[int, KartenZeile] = {}
        self.cpo_gruppen: dict[str | None, dict] = defaultdict(dict)  # CPO → Schlüssel → CpoPerson
        self.cpo_msp: dict[str | None, dict[str, Summe]] = defaultdict(lambda: defaultdict(Summe))
        self.cpo_msp_art: dict[str | None, dict] = defaultdict(lambda: defaultdict(lambda: defaultdict(Summe)))
        self.rohladungen: list[Rohladung] = []
        # Monatsteile: nur bei ganzen Monaten (sonst zählte ein angeschnittener Monat anders als seine eigene Auswertung)
        self.ganze_monate = mit_personen and z.von.day == 1 and (z.bis + timedelta(days=1)).day == 1
        self.m_personen: dict[date, dict[int, FahrerZeile]] = defaultdict(dict)
        self.m_msp: dict[date, dict[str, Summe]] = defaultdict(lambda: defaultdict(Summe))
        self.m_cpo: dict[date, dict[str | None, Summe]] = defaultdict(lambda: defaultdict(Summe))
        self.karten_anzeige: dict = {}

    def _cpo_buchen(self, v: Ladevorgang, werte: tuple, art: str, fahrer: Fahrer | None = None) -> None:
        if v.ladeart != Ladeart.oeffentlich:
            return
        schl = fahrer.id if fahrer else art
        gruppe = self.cpo_gruppen[v.betreiber_id].setdefault(
            schl, CpoPerson(fahrer.name if fahrer else self.SAMMEL[art], art, fahrer))
        gruppe.buchen(v.ladekarte, werte)
        stromart = v.stromart if v.stromart in ("AC", "DC") else None
        self.cpo_msp[v.betreiber_id][v.msp.name].vorgang(*werte)
        self.cpo_msp_art[v.betreiber_id][stromart][v.msp.name].vorgang(*werte)
        if art != "gaeste" and v.kwh > 0:
            self.rohladungen.append(Rohladung(stichtag(v.start), art, fahrer, v.fahrzeug, v.ladekarte, v.msp.name,
                                         v.msp_id, v.betreiber_id, stromart, v.kwh, werte[1]))

    def _karten_zeile(self, karte: Ladekarte) -> KartenZeile:
        return self.karten_nutzung.setdefault(karte.id, KartenZeile(karte))

    def _zeile(self, fz: Fahrzeug) -> FahrzeugZeile:
        if fz.id not in self.zeilen:
            self.zeilen[fz.id] = FahrzeugZeile(fz)
        return self.zeilen[fz.id]

    def ladevorgaenge(self) -> None:
        for v in self.db.scalars(select(Ladevorgang).where(zeitbedingung(Ladevorgang.start, self.z))
                            .options(selectinload(Ladevorgang.fahrzeug), selectinload(Ladevorgang.msp),
                                     selectinload(Ladevorgang.ladekarte), selectinload(Ladevorgang.ladeort))):
            werte = self._werte(v)
            self._nach_ort_und_anbieter(v, werte)
            if v.ladekarte is not None and v.ladekarte.ist_gastkarte:  # auch mit eingetragenem Fahrzeug (ADR 0012)
                self.gaeste.vorgang(*werte)
                if self.mit_personen:
                    self._cpo_buchen(v, werte, "gaeste")
                continue
            self._nach_fahrzeug(v, werte)
            if self.mit_personen:
                self._nach_person(v, werte)

    def _werte(self, v: Ladevorgang) -> tuple:
        """Argumente für Summe.vorgang: kWh, Kosten, Ladeart, geschätzt, geschätzte USt., Tankkosten, Monat."""
        erg = kosten_dienst.fuer_vorgang(self.k, v)
        monat_tag = stichtag(v.start)
        monat = monat_tag.replace(day=1)
        return (v.kwh, erg.kosten, v.ladeart, v.kwh_geschaetzt, erg.geschaetzt_in_kosten,
                self.sprit(v.kwh, monat_tag) if self.sprit else NULL, monat)

    def _nach_ort_und_anbieter(self, v: Ladevorgang, werte: tuple) -> None:
        self.msp[v.msp.name].vorgang(*werte)
        self.laender[v.land].vorgang(*werte)
        self.cpo[v.betreiber_id].vorgang(*werte)
        if self.ganze_monate:
            self.m_msp[werte[-1]][v.msp.name].vorgang(*werte)
            self.m_cpo[werte[-1]][v.betreiber_id].vorgang(*werte)
        if v.ladeort is not None and v.ladeart == Ladeart.oeffentlich:
            self.ladeorte.setdefault(v.ladeort.id, (v.ladeort, Summe()))[1].vorgang(*werte)
        if v.ladekarte is not None:
            self._karten_zeile(v.ladekarte).summe.vorgang(*werte)

    def _nach_fahrzeug(self, v: Ladevorgang, werte: tuple) -> None:
        monat_tag, monat = stichtag(v.start), werte[-1]
        if v.fahrzeug is not None:
            fz = self._zeile(v.fahrzeug)
            fz.summe.vorgang(*werte)
            fz.je_monat[monat].vorgang(*werte)
            fz.msp[v.msp.name].vorgang(*werte)
            fz.standorte[v.standort or "unbekannt"].vorgang(*werte)
        else:
            zk = karten_zuordnung_am(self.db, v.ladekarte_id, monat_tag) if v.ladekarte_id else None
            if zk is not None and zk.fahrer_id is not None and ohne_dienstwagen_am(self.db, zk.fahrer_id, monat_tag):
                self.ohne_dienstwagen.vorgang(*werte)  # Person bewusst ohne Dienstwagen – begründet
            else:
                self.nicht_zugeordnet.vorgang(*werte)

    def _nach_person(self, v: Ladevorgang, werte: tuple) -> None:
        """Person zum Ladezeitpunkt (Stichtag Ladebeginn, wie bei der Fahrzeugzuordnung)."""
        monat = werte[-1]
        schluessel = (v.ladekarte_id, v.fahrzeug_id, stichtag(v.start))
        if schluessel not in self.personen_cache:
            self.personen_cache[schluessel] = fahrer_beim_laden(self.db, v.ladekarte, v.fahrzeug, schluessel[2])
        fahrer = self.personen_cache[schluessel]
        oeffentlich = v.ladeart == Ladeart.oeffentlich
        if len(fahrer) > 1:
            self._cpo_buchen(v, werte, "pool")
        elif fahrer:
            self._cpo_buchen(v, werte, "person", fahrer[0])
        else:
            self._cpo_buchen(v, werte, "ohne")
        if len(fahrer) > 1:
            self.nicht_eindeutig.vorgang(*werte)
            if oeffentlich:
                self.nicht_eindeutig_oeffentlich.vorgang(*werte)
        elif fahrer:
            pz = self.personen.setdefault(fahrer[0].id, FahrerZeile(fahrer[0]))
            pz.summe.vorgang(*werte)
            pz.je_monat[monat].vorgang(*werte)
            if self.ganze_monate:
                self.m_personen[monat].setdefault(fahrer[0].id, FahrerZeile(fahrer[0])).summe.vorgang(*werte)
            if oeffentlich:
                pz.summe_oeffentlich.vorgang(*werte)
            pz.fahrzeuge[v.fahrzeug.kennzeichen if v.fahrzeug else "ohne Fahrzeug"].vorgang(*werte)
            pz.msp[v.msp.name].vorgang(*werte)
            pz.standorte[v.standort or "unbekannt"].vorgang(*werte)
            pz.karten_roh[v.ladekarte].vorgang(*werte)
            if oeffentlich:
                pz.cpo[v.betreiber_id or "unbekannt"].vorgang(*werte)

    def gebuehren(self) -> None:
        """Zeitraum über Leistungsbeginn; Fahrzeug am Ende des Leistungszeitraums."""
        for g in self.db.scalars(select(Gebuehr).join(Import).where(
                or_(and_(Gebuehr.zeitraum_von.is_not(None), Gebuehr.zeitraum_von <= self.z.bis),
                    Gebuehr.zeitraum_von.is_(None)))
                .options(selectinload(Gebuehr.import_).selectinload(Import.msp), selectinload(Gebuehr.ladekarte))):
            tag = gebuehr_stichtag(g)
            if tag is None or not self.z.von <= tag <= self.z.bis:
                continue
            ladeart = g.import_.ladeart
            karte = g.ladekarte
            gast = karte is not None and karte.ist_gastkarte
            fz = fahrzeug_fuer_karte(self.db, karte, g.zeitraum_bis or tag) if karte and not gast else None
            erg = kosten_dienst.fuer_gebuehr(self.k, g, g.zeitraum_bis or tag, ladeart == Ladeart.privat)
            betrag = (erg.kosten, ladeart, erg.geschaetzt_in_kosten)
            if g.import_.msp:
                self.msp[g.import_.msp.name].gebuehr(*betrag)
                if self.ganze_monate:
                    self.m_msp[tag.replace(day=1)][g.import_.msp.name].gebuehr(*betrag)
            if karte is not None:
                self._karten_zeile(karte).summe.gebuehr(*betrag)
            if gast:
                self.gaeste.gebuehr(*betrag)
                continue
            if fz is None:
                self.gebuehren_ohne.gebuehr(*betrag)
            else:
                self._zeile(fz).summe.gebuehr(*betrag)
                self._zeile(fz).je_monat[tag.replace(day=1)].gebuehr(*betrag)
                if g.import_.msp:
                    self._zeile(fz).msp[g.import_.msp.name].gebuehr(*betrag)

    def pauschalen_buchen(self) -> None:
        for p in self.db.scalars(select(Pauschale).where(Pauschale.monat >= self.z.von, Pauschale.monat <= self.z.bis)):
            self.pauschalen.pauschale(p.kwh, p.betrag_netto, p.ladeart,
                                      self.sprit(p.kwh, p.monat) if self.sprit else NULL, p.anzahl)

    def fahrer_je_fahrzeug(self) -> None:
        stichtag_heute = heute()
        for fz_id, fz_zeile in self.zeilen.items():
            perioden = self.db.scalars(select(ZuordnungFahrerFahrzeug).where(
                ZuordnungFahrerFahrzeug.fahrzeug_id == fz_id, ZuordnungFahrerFahrzeug.gueltig_ab <= self.z.bis,
                or_(ZuordnungFahrerFahrzeug.gueltig_bis.is_(None), ZuordnungFahrerFahrzeug.gueltig_bis >= self.z.von))
                .options(selectinload(ZuordnungFahrerFahrzeug.fahrer))
                .order_by(ZuordnungFahrerFahrzeug.gueltig_ab)).all()
            fz_zeile.fahrer_im_zeitraum = list(dict.fromkeys(p.fahrer.name for p in perioden))
            fz_zeile.fahrer_aktuell = [f.name for f in fahrer_von_fahrzeug_am(self.db, fz_id, stichtag_heute)]

    def karten(self) -> None:
        """Ladekarten-Nutzung: alle aktiven Karten (auch ungenutzte) plus genutzte inaktive."""
        for karte in self.db.scalars(select(Ladekarte).where(Ladekarte.aktiv).options(selectinload(Ladekarte.msp))):
            self._karten_zeile(karte)
        stand = min(self.z.bis, heute())
        for kz in self.karten_nutzung.values():
            if kz.karte.ist_gastkarte:
                kz.zugeordnet = "Gäste"
            elif zo := karten_zuordnung_am(self.db, kz.karte.id, stand):
                kz.zugeordnet = zo.ziel_name

    def karten_benennen(self) -> None:
        """Anzeigenamen der Karten im Zeitraum (wer sie hatte) – für Tabellen, Reports und CPO-Details."""
        from app.services import kartenanzeige
        alle_karten = {kz.karte for kz in self.karten_nutzung.values()}
        alle_karten |= {k for g in self.cpo_gruppen.values() for p in g.values() for k, _ in p.karten.values() if k}
        alle_karten |= {k for pz in self.personen.values() for k in pz.karten_roh if k}
        self.karten_anzeige = kartenanzeige.fuer_zeitraum(self.db, alle_karten, self.z.von, self.z.bis)
        for pz in self.personen.values():
            namen = kartenanzeige.namen_fuer_person([self.karten_anzeige[k.id] for k in pz.karten_roh if k], pz.fahrer.id)
            pz.karten = {namen[k.id] if k else "ohne Karte": s
                         for k, s in sorted(pz.karten_roh.items(), key=lambda e: -e[1].kosten)}

    def _cpo_details(self) -> dict[str | None, CpoDetail]:
        nach_preis = lambda e: (e[1].preis is None, e[1].preis or 0, e[0].lower())  # noqa: E731
        cpo_details = {}
        for code, gruppen in self.cpo_gruppen.items():
            d = CpoDetail(code, sorted(gruppen.values(), key=lambda g: (g.art != "person", -g.summe.kosten, g.name.lower())),
                          sorted(self.cpo_msp[code].items(), key=nach_preis),
                          {art: sorted(m.items(), key=nach_preis)
                           for art, m in sorted(self.cpo_msp_art[code].items(), key=lambda e: list(STROMARTEN_VERGLEICH).index(e[0]))})
            d.massstab_berechnen()
            cpo_details[code] = d
        return cpo_details

    def ergebnis(self, vollstaendigkeit) -> Auswertung:
        z, einst = self.z, self.einst
        karten_zeilen = sorted(self.karten_nutzung.values(),
                               key=lambda k: (-k.summe.anzahl, -k.summe.kwh, k.karte.kennung.lower()))

        fahrzeug_zeilen = sorted(self.zeilen.values(), key=lambda r: r.fahrzeug.kennzeichen)
        fahrer_zeilen = sorted(self.personen.values(), key=lambda r: r.fahrer.name.lower())
        topliste = topliste_berechnen(fahrer_zeilen, self.einst.topliste_m, self.einst.topliste_mindestmenge)
        topliste.nicht_eindeutig = self.nicht_eindeutig
        topliste_oeffentlich = topliste_berechnen(fahrer_zeilen, self.einst.topliste_m, self.einst.topliste_mindestmenge,
                                                  nur_oeffentlich=True)
        topliste_oeffentlich.nicht_eindeutig = self.nicht_eindeutig_oeffentlich
        return Auswertung(
            vollstaendigkeit=vollstaendigkeit,
            zeitraum=z, fahrzeuge=fahrzeug_zeilen, co2e_je_kwh=einst.co2e_ersparnis_je_kwh,
            tank=self.sprit is not None, verbrauch_e=einst.co2e_verbrauch_e, verbrauch_verbrenner=einst.co2e_verbrauch_verbrenner,
            sprit_art=einst.sprit_art, msp=sorted(self.msp.items(), key=lambda e: e[0].lower()),
            fahrzeuge_summe=sum((r.summe for r in fahrzeug_zeilen), Summe()),
            nicht_zugeordnet=self.nicht_zugeordnet, ohne_dienstwagen=self.ohne_dienstwagen, gaeste=self.gaeste, gebuehren_nicht_zuordenbar=self.gebuehren_ohne,
            pauschalen=self.pauschalen, topliste=topliste, topliste_oeffentlich=topliste_oeffentlich, fahrer=fahrer_zeilen,
            karten=karten_zeilen, fahrer_nicht_eindeutig=self.nicht_eindeutig,
            laender=sorted(self.laender.items(), key=lambda e: (-e[1].kwh, e[0] or "~")),
            cpo=sorted(self.cpo.items(), key=lambda e: (e[0] is None, -e[1].kwh, e[0] or "")),
            ladeorte=sorted(self.ladeorte.values(), key=lambda e: (-e[1].anzahl, -e[1].kwh, e[0].adresse)),
            cpo_personen=self._cpo_details(), oeffentliche_ladungen=self.rohladungen,
            karten_anzeige=self.karten_anzeige,
            monatsteile={m: Monatsteil(zeitraum_mit(m, "monat"),
                                       sorted(self.m_personen[m].values(), key=lambda r: r.fahrer.name.lower()),
                                       sorted(self.m_msp[m].items(), key=lambda e: e[0].lower()),
                                       sorted(self.m_cpo[m].items(), key=lambda e: (e[0] is None, -e[1].kwh, e[0] or "")))
                         for m in set(self.m_personen) | set(self.m_msp) | set(self.m_cpo)} if self.ganze_monate else None)


@mit_vorgeladenen_zuordnungen
def auswerten(db: Session, z: Zeitraum, einst: AppEinstellungen, mit_personen: bool = True,
              mit_vollstaendigkeit: bool | None = None) -> Auswertung:
    """`mit_personen=False`: ohne Zurechnung zu Fahrer:innen (schneller, z. B. für Vergleichszeiträume).
    `mit_vollstaendigkeit` (Standard wie `mit_personen`): Vollständigkeitsprüfung für Ø pro Monat (ADR 0028)."""
    r = _Rechner(db, z, einst, mit_personen)
    r.ladevorgaenge()
    r.gebuehren()
    r.pauschalen_buchen()
    if mit_personen:
        r.fahrer_je_fahrzeug()
    r.karten()
    if mit_personen:
        r.karten_benennen()
    vollstaendigkeit = None
    if mit_personen if mit_vollstaendigkeit is None else mit_vollstaendigkeit:
        from app.services import vollstaendigkeit as pruefung  # spät: das Modul importiert dieses
        vollstaendigkeit = pruefung.pruefen(db, z, einst)
    return r.ergebnis(vollstaendigkeit)


# ------------------------------------------------------------------ Vergleich mit Vorperioden (Dashboard)

@dataclass
class Vergleich:
    """Abweichung der Kennzahlen vom Durchschnitt der Vorperioden (relativ, 0,12 = +12 %)."""
    basis: str  # z. B. „07/2026 – 09/2026“
    perioden: int  # Anzahl Vorperioden mit Daten
    referenz: Summe  # Summe über die Vorperioden
    kwh: Decimal | None
    kosten: Decimal | None
    preis: Decimal | None
    anzahl: Decimal | None
    oeffentlich_pp: Decimal | None  # Anteil öffentlich (kWh): Differenz in Prozentpunkten

    @property
    def kwh_schnitt(self) -> Decimal:
        return self.referenz.kwh / self.perioden

    @property
    def kosten_schnitt(self) -> Decimal:
        return self.referenz.kosten / self.perioden

    @property
    def anzahl_schnitt(self) -> Decimal:
        return Decimal(self.referenz.anzahl) / self.perioden


def _relativ(wert: Decimal, referenz: Decimal | None) -> Decimal | None:
    return (Decimal(wert) - referenz) / referenz if referenz else None


def vergleichen(aktuell: Summe, vorher: list[tuple[Zeitraum, Summe]]) -> Vergleich | None:
    """Vergleich mit dem Durchschnitt der Vorperioden; Perioden ohne Daten zählen nicht mit."""
    mit_daten = [(z, s) for z, s in vorher if not s.leer]
    if not mit_daten:
        return None
    n = len(mit_daten)
    ref = sum((s for _, s in mit_daten), Summe())
    zeitraeume = sorted(z for z, _ in mit_daten)
    basis = zeitraeume[0].label if n == 1 else f"{zeitraeume[0].label} – {zeitraeume[-1].label}"
    oeff_akt, oeff_ref = aktuell.anteil_oeffentlich_kwh, ref.anteil_oeffentlich_kwh
    return Vergleich(
        basis=basis, perioden=n, referenz=ref,
        kwh=_relativ(aktuell.kwh, ref.kwh / n), kosten=_relativ(aktuell.kosten, ref.kosten / n),
        preis=_relativ(aktuell.preis, ref.preis) if aktuell.preis is not None else None,
        anzahl=_relativ(Decimal(aktuell.anzahl), Decimal(ref.anzahl) / n),
        oeffentlich_pp=(oeff_akt - oeff_ref) * 100 if oeff_akt is not None and oeff_ref is not None else None)
