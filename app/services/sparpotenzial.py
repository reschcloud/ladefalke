# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Sparpotenzial als Maßnahmen (SPEC Abschnitt 6, ADR 0029) – rein lesend, auf Basis einer Auswertung mit Personen.

Grundlage sind die öffentlichen Ladungen des Zeitraums (ohne Gastkarten), zusammengefasst zu Posten: dieselbe Person
(bzw. Sammelzeile Poolfahrzeug / ohne Fahrer:in), dasselbe Fahrzeug, dieselbe Karte, derselbe CPO, dieselbe Stromart
und dieselben verfügbaren Karten. Verfügbar sind am Ladetag die genutzte Karte, die persönlichen Karten der Person und
die Karten des Fahrzeugs (ohne Fahrzeug: das Fahrzeug der Person an diesem Tag).

Preise je CPO, Stromart und MSP kommen aus dem Zeitraum (`CpoDetail.preise`, Mindestmenge `SPAR_MINDEST_KWH`). Der
eigene MSP eines Postens zählt mit dessen tatsächlichen Kosten, nie mit dem Ø der Flotte.

Reihenfolge (keine Doppelzählung – jede Stufe rechnet auf dem Stand der vorigen weiter):
1. Karte wählen: günstigster verfügbarer MSP statt des genutzten.
2. Karte ausgeben / umhängen / freie Karte zuweisen: gierig, größter Netto-Betrag zuerst (nur eindeutige Personen).
3. Karte kündigen: Gebühren der Karte im Zeitraum gegen die Mehrkosten ihrer Nutzer ohne sie.
Regeln für alle (je CPO und Ziel-MSP) fassen Stufe 1 nur anders zusammen.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import heute
from app.models import Fahrer, Fahrzeug, Gebuehr, Import, Ladeart, Ladekarte, ZuordnungKarte
from app.services import kosten as kosten_dienst
from app.services.auswertung import STROMARTEN_VERGLEICH, Auswertung, gebuehr_stichtag
from app.services.zuordnung import fahrzeug_von_fahrer_am, vorgeladen

NULL = Decimal(0)
CENT = Decimal("0.01")
NEU = -1  # Karten-ID-Platzhalter: neu ausgegebene Karte
KURZ_MONATE = 6  # darunter weist die Seite deutlich auf die dünne Datenlage hin
ARTEN = {"wahl": "Andere Karte nehmen", "neu": "Karte ausgeben", "umhaengen": "Karte umhängen",
         "zuweisen": "Freie Karte zuweisen", "kuendigen": "Karte kündigen"}


def _cent(wert: Decimal) -> Decimal:
    return wert.quantize(CENT)


# ------------------------------------------------------------------ Posten

@dataclass
class Posten:
    art: str  # person | pool | ohne
    fahrer: Fahrer | None
    fahrzeug: Fahrzeug | None
    karte: Ladekarte | None
    msp: str
    msp_id: int
    cpo: str | None
    stromart: str | None
    preise: dict[str, Decimal]  # MSP → Ø €/kWh bei diesem CPO und dieser Stromart (nur mit Mindestmenge)
    verfuegbar: dict[str, set]  # MSP → IDs der verfügbaren Karten (genutzte Karte ohne ID: None; neue: NEU)
    kwh: Decimal = NULL
    kosten: Decimal = NULL
    anzahl: int = 0
    basis: Decimal = NULL  # günstigste Kosten mit den derzeit verfügbaren Karten (Stand der Maßnahmen)
    wahl: Decimal = NULL  # Ersparnis durch Karte wählen
    wahl_ziel: str | None = None
    fehlt: Decimal = NULL  # Ersparnis mit dem günstigsten nicht verfügbaren MSP (brutto, für die CPO-Seite)
    fehlt_ziel: str | None = None

    @property
    def schluessel(self) -> int | str:
        return self.fahrer.id if self.art == "person" else self.art

    def msps(self) -> set[str]:
        return {m for m, ids in self.verfuegbar.items() if ids}

    def kosten_mit(self, msps: set[str]) -> Decimal | None:
        """Günstigste Kosten, wenn nur diese MSP verfügbar sind; None ohne verwendbare Karte."""
        werte = [self.kosten] if self.msp in msps else []
        werte += [self.kwh * self.preise[m] for m in msps if m in self.preise and m != self.msp]
        return min(werte) if werte else None

    def guenstigster(self, msps) -> str | None:
        kandidaten = [m for m in msps if m in self.preise and m != self.msp]
        return min(kandidaten, key=lambda m: (self.preise[m], m)) if kandidaten else None

    @property
    def preis(self) -> Decimal:
        return self.kosten / self.kwh

    def preis_ziel(self, msp: str) -> Decimal:
        return self.preise[msp]


@dataclass
class Teil:
    """Anteil einer Maßnahme bei einem CPO und einer Stromart."""
    cpo: str | None
    stromart: str | None
    kwh: Decimal = NULL
    kosten: Decimal = NULL  # Kosten vorher (Stand vor der Maßnahme)
    preis_ziel: Decimal | None = None
    betrag: Decimal = NULL  # Ersparnis (bzw. Mehrkosten bei den bisherigen Nutzern)
    anzahl: int = 0
    wer: str | None = None  # bei Mehrkosten: wer sie trägt

    @property
    def preis(self) -> Decimal | None:
        return self.kosten / self.kwh if self.kwh else None

    @property
    def stromart_text(self) -> str:
        return STROMARTEN_VERGLEICH[self.stromart]


def _teile(eintraege, preis_von=None, wer_von=None) -> list[Teil]:
    """(Posten, Betrag) je CPO und Stromart (und ggf. Person) zusammenfassen, größter Betrag zuerst."""
    teile: dict[tuple, Teil] = {}
    for p, betrag, vorher in eintraege:
        wer = wer_von(p) if wer_von else None
        t = teile.setdefault((p.cpo, p.stromart, wer), Teil(p.cpo, p.stromart, wer=wer))
        t.kwh += p.kwh
        t.kosten += vorher
        t.betrag += betrag
        t.anzahl += p.anzahl
        if preis_von:
            t.preis_ziel = preis_von(p)
    for t in teile.values():
        t.betrag = _cent(t.betrag)
    return sorted(teile.values(), key=lambda t: (-t.betrag, t.cpo or "~"))


# ------------------------------------------------------------------ Maßnahmen

@dataclass
class Massnahme:
    art: str  # wahl | neu | umhaengen | zuweisen | kuendigen
    wer: str  # betroffene Person (bei „wahl“ auch Poolfahrzeug / ohne Fahrer:in)
    fahrer: Fahrer | None = None
    fahrzeug: Fahrzeug | None = None
    msp_bisher: str | None = None  # wahl: genutzter MSP; kündigen: MSP der Karte
    msp_ziel: str | None = None
    karte: Ladekarte | None = None  # umhängen, zuweisen, kündigen
    inhaber: str | None = None  # bisherige Zuordnung der Karte („Fahrer:in …“, „Fahrzeug …“)
    gewinn: Decimal = NULL  # gesparte Ladekosten
    verlust: Decimal = NULL  # Mehrkosten der bisherigen Nutzer (umhängen, kündigen)
    gebuehr: Decimal | None = None  # neu: Grundgebühr im Zeitraum; kündigen: gesparte Gebühren; None = unbekannt
    teile: list[Teil] = field(default_factory=list)
    verlust_teile: list[Teil] = field(default_factory=list)
    alternative: str | None = None  # die andere Variante (neue Karte ↔ umhängen) mit ihrem Netto-Betrag
    filter: list[tuple[str, str]] = field(default_factory=list)  # Parameter für die Liste der Ladevorgänge

    @property
    def titel(self) -> str:
        return ARTEN[self.art]

    @property
    def netto(self) -> Decimal:
        if self.art == "neu":
            return self.gewinn - (self.gebuehr or NULL)
        if self.art == "kuendigen":
            return (self.gebuehr or NULL) - self.verlust
        return self.gewinn - self.verlust

    @property
    def kwh(self) -> Decimal:
        return sum((t.kwh for t in self.teile), NULL)

    @property
    def anzahl(self) -> int:
        return sum(t.anzahl for t in self.teile)

    @property
    def cpos(self) -> list[str | None]:
        return list(dict.fromkeys(t.cpo for t in self.teile))


@dataclass
class Regel:
    """„Bei CPO X (Stromart) mit MSP Y laden“ – Summe der Maßnahmen „Karte wählen“ bei diesem CPO."""
    cpo: str | None
    stromart: str | None
    msp_ziel: str
    preis_ziel: Decimal
    gewinn: Decimal = NULL
    kwh: Decimal = NULL
    anzahl: int = 0
    wer: dict[str, Decimal] = field(default_factory=dict)  # Person → Ersparnis
    msp_bisher: set[str] = field(default_factory=set)

    @property
    def stromart_text(self) -> str:
        return STROMARTEN_VERGLEICH[self.stromart]


@dataclass
class CpoZeile:
    """Für die CPO-Detailseite: Sparpotenzial einer Person mit einer Karte bei diesem CPO (alle Stromarten)."""
    wahl: Decimal = NULL
    fehlt: Decimal = NULL
    posten: list[Posten] = field(default_factory=list)

    @property
    def summe(self) -> Decimal:
        return self.wahl + self.fehlt

    @property
    def tooltip(self) -> str:
        zeilen = []
        for p in sorted(self.posten, key=lambda p: list(STROMARTEN_VERGLEICH).index(p.stromart)):
            teile = [f"{STROMARTEN_VERGLEICH[p.stromart]}: {_zahl(p.preis)} €/kWh"]
            if p.wahl_ziel:
                teile.append(f"eigene Karte {p.wahl_ziel} {_zahl(p.preis_ziel(p.wahl_ziel))} €/kWh → {_geld(p.wahl)}")
            if p.fehlt_ziel:
                teile.append(f"fehlende Karte {p.fehlt_ziel} {_zahl(p.preis_ziel(p.fehlt_ziel))} €/kWh "
                             f"→ {_geld(p.fehlt)}")
            if len(teile) == 1:
                teile.append("keine günstigere Karte" if p.preise else "kein Vergleich")
            zeilen.append(", ".join(teile))
        return "\n".join(zeilen)


def _zahl(wert: Decimal) -> str:
    return f"{wert:.2f}".replace(".", ",")


def _geld(wert: Decimal) -> str:
    from app.formatierung import geld
    return geld(wert)


@dataclass
class Sparpotenzial:
    zeitraum: object
    massnahmen: list[Massnahme]
    regeln: list[Regel]
    oeffentliche_kosten: Decimal  # alle öffentlichen Ladekosten (Bezugsgröße für den Anteil, inkl. Gäste)
    ladungen: int  # öffentliche Ladungen mit kWh, die eingeflossen sind
    monate: Decimal  # Monate des Zeitraums bis heute (Grundgebühr, Hochrechnung)
    ohne_person: Decimal  # brutto-Potenzial fehlender Karten bei Ladungen ohne eindeutige Person (nicht gezählt)
    grundgebuehren: dict[str, Decimal | None]  # MSP → Ø Gebühren je Karte und Monat (None = unbekannt)
    je_cpo: dict[str | None, dict[tuple, CpoZeile]] = field(default_factory=dict)  # CPO → (Person, Karte) → Zeile

    def summe(self, *arten: str) -> Decimal:
        return sum((m.netto for m in self.massnahmen if m.art in arten), NULL)

    @property
    def wahl(self) -> Decimal:
        return self.summe("wahl")

    @property
    def karten(self) -> Decimal:
        return self.summe("neu", "umhaengen", "zuweisen")

    @property
    def kuendigen(self) -> Decimal:
        return self.summe("kuendigen")

    @property
    def gesamt(self) -> Decimal:
        return sum((m.netto for m in self.massnahmen), NULL)

    @property
    def anteil(self) -> Decimal | None:
        return self.gesamt / self.oeffentliche_kosten if self.oeffentliche_kosten else None

    def pro_jahr(self, betrag: Decimal) -> Decimal | None:
        return betrag * 12 / self.monate if self.monate else None

    @property
    def kurz(self) -> bool:
        return self.monate < KURZ_MONATE

    def anzahl(self, *arten: str) -> int:
        return sum(1 for m in self.massnahmen if m.art in arten)

    # CPO-Detailseite
    def cpo_zeile(self, cpo: str | None, schluessel, karte: Ladekarte | None) -> CpoZeile:
        return self.je_cpo.get(cpo, {}).get((schluessel, karte.id if karte else None), CpoZeile())

    def cpo_person(self, cpo: str | None, schluessel) -> CpoZeile:
        zeilen = [z for (s, _), z in self.je_cpo.get(cpo, {}).items() if s == schluessel]
        return CpoZeile(sum((z.wahl for z in zeilen), NULL), sum((z.fehlt for z in zeilen), NULL))

    def cpo_summe(self, cpo: str | None) -> CpoZeile:
        zeilen = self.je_cpo.get(cpo, {}).values()
        return CpoZeile(sum((z.wahl for z in zeilen), NULL), sum((z.fehlt for z in zeilen), NULL))


# ------------------------------------------------------------------ Berechnung

def _wer(p: Posten) -> str:
    if p.art == "person":
        return p.fahrer.name
    kz = p.fahrzeug.kennzeichen if p.fahrzeug else None
    if p.art == "pool":
        return f"Poolfahrzeug {kz}" if kz else "Poolfahrzeug (Person nicht eindeutig)"
    return f"{kz} (ohne Fahrer:in)" if kz else "ohne Fahrer:in"


def _filter(wer: Posten, teile: list[Teil], msp_id: int | None = None) -> list[tuple[str, str]]:
    f = [("ladeart", "oeffentlich")]
    if wer.art == "person":
        f.append(("fahrer", str(wer.fahrer.id)))
    elif wer.fahrzeug is not None:
        f.append(("fahrzeug_id", str(wer.fahrzeug.id)))
    else:
        f.append(("fahrer", "ohne"))
    cpos = list(dict.fromkeys(t.cpo for t in teile))
    if None not in cpos:
        f += [("betreiber", c) for c in cpos]
    if msp_id is not None:
        f.append(("msp_id", str(msp_id)))
    return f


def grundgebuehren_je_monat(db: Session, bis: date) -> dict[str, Decimal]:
    """MSP → Ø Gebühren je Karte und Monat (tatsächliche Kosten) in den 12 Monaten bis `bis`; nur Gebühren mit Karte,
    ohne Gastkarten."""
    index = bis.year * 12 + bis.month - 1 - 11  # Monatserster elf Monate vor dem Monat von `bis`
    von = date(index // 12, index % 12 + 1, 1)
    k = kosten_dienst.kontext(db)
    summen: dict[str, Decimal] = defaultdict(Decimal)
    monate: dict[str, set] = defaultdict(set)
    for g in db.scalars(select(Gebuehr).join(Import).where(Gebuehr.ladekarte_id.is_not(None))
                        .options(selectinload(Gebuehr.import_), selectinload(Gebuehr.ladekarte)
                                 .selectinload(Ladekarte.msp))):
        tag = gebuehr_stichtag(g)
        if tag is None or not von <= tag <= bis or g.ladekarte.ist_gastkarte:
            continue
        erg = kosten_dienst.fuer_gebuehr(k, g, g.zeitraum_bis or tag, g.import_.ladeart == Ladeart.privat)
        name = g.ladekarte.msp.name
        summen[name] += erg.kosten
        monate[name].add((g.ladekarte_id, tag.replace(day=1)))
    return {m: summen[m] / len(monate[m]) for m in summen if monate[m]}


def berechnen(db: Session, a: Auswertung) -> Sparpotenzial:
    with vorgeladen(db):
        r = _Rechner(db, a)
        r.karte_waehlen()
        r.regeln_ableiten()
        r.karten_verteilen()
        r.karten_kuendigen()
        return r.ergebnis()


def _gilt(zo, tag: date) -> bool:
    return zo.gueltig_ab <= tag and (zo.gueltig_bis is None or zo.gueltig_bis >= tag)


class _Rechner:
    """Die Stufen des Sparpotenzials (ADR 0029) nacheinander; jede baut auf den Posten und Maßnahmen der vorigen auf."""

    def __init__(self, db: Session, a: Auswertung) -> None:
        self.db, self.a = db, a
        self.stand = min(a.zeitraum.bis, heute())
        self.monate = a.zeitraum.monate_bisher
        self.massnahmen: list[Massnahme] = []
        self._zuordnungen_laden()
        self._posten_bilden()

    def _zuordnungen_laden(self) -> None:
        """Kartenzuordnungen je Person und Fahrzeug (Gastkarten nie)."""
        self.je_fahrer, self.je_fahrzeug, self.je_karte = defaultdict(list), defaultdict(list), defaultdict(list)
        for zo in self.db.scalars(select(ZuordnungKarte).options(
                selectinload(ZuordnungKarte.ladekarte).selectinload(Ladekarte.msp),
                selectinload(ZuordnungKarte.fahrer), selectinload(ZuordnungKarte.fahrzeug))):
            if zo.ladekarte.ist_gastkarte:
                continue
            self.je_karte[zo.ladekarte_id].append(zo)
            if zo.fahrer_id is not None:
                self.je_fahrer[zo.fahrer_id].append(zo)
            else:
                self.je_fahrzeug[zo.fahrzeug_id].append(zo)

    def _inhaber(self, karte_id: int) -> str | None:
        """Wem die Karte zum Ende des Zeitraums (bzw. heute) zugeordnet ist: Name der Person oder „Fahrzeug …“."""
        zo = next((zo for zo in self.je_karte.get(karte_id, ()) if _gilt(zo, self.stand)), None)
        if zo is None:
            return None
        return zo.fahrer.name if zo.fahrer is not None else f"Fahrzeug {zo.fahrzeug.kennzeichen}"

    def _inhaber_fahrer(self, karte_id: int) -> int | None:
        zo = next((zo for zo in self.je_karte.get(karte_id, ()) if _gilt(zo, self.stand)), None)
        return zo.fahrer_id if zo else None

    def _posten_bilden(self) -> None:
        posten: dict[tuple, Posten] = {}
        for r in self.a.oeffentliche_ladungen:
            d = self.a.cpo_personen.get(r.cpo)
            verfuegbar: dict[str, set] = defaultdict(set)
            verfuegbar[r.msp].add(r.karte.id if r.karte else None)
            fahrzeug = r.fahrzeug
            if r.art == "person":
                for zo in self.je_fahrer.get(r.fahrer.id, ()):
                    if _gilt(zo, r.tag):
                        verfuegbar[zo.ladekarte.msp.name].add(zo.ladekarte_id)
                if fahrzeug is None:
                    fahrzeug = fahrzeug_von_fahrer_am(self.db, r.fahrer.id, r.tag)
            if fahrzeug is not None:
                for zo in self.je_fahrzeug.get(fahrzeug.id, ()):
                    if _gilt(zo, r.tag):
                        verfuegbar[zo.ladekarte.msp.name].add(zo.ladekarte_id)
            schluessel = (r.art, r.fahrer.id if r.fahrer else None, fahrzeug.id if fahrzeug else None,
                          r.karte.id if r.karte else None, r.msp, r.cpo, r.stromart,
                          frozenset((m, k) for m, ids in verfuegbar.items() for k in ids))
            p = posten.get(schluessel)
            if p is None:
                p = posten[schluessel] = Posten(r.art, r.fahrer, fahrzeug, r.karte, r.msp, r.msp_id, r.cpo, r.stromart,
                                                d.preise(r.stromart) if d else {}, verfuegbar)
            p.kwh += r.kwh
            p.kosten += r.kosten
            p.anzahl += 1
        self.alle = list(posten.values())
        self.karte_posten: dict[int, list[Posten]] = defaultdict(list)
        for p in self.alle:
            for ids in p.verfuegbar.values():
                for kid in ids:
                    if kid is not None:
                        self.karte_posten[kid].append(p)

    def karte_waehlen(self) -> None:
        """Stufe 1: Karte wählen; dazu das Brutto-Potenzial fehlender Karten für die CPO-Seite."""
        self.je_cpo: dict[str | None, dict[tuple, CpoZeile]] = defaultdict(dict)
        for p in self.alle:
            p.basis = p.kosten_mit(p.msps())
            p.wahl = p.kosten - p.basis
            if p.wahl > 0:
                p.wahl_ziel = p.guenstigster(p.msps())
            fehlend = p.guenstigster(set(p.preise) - p.msps())
            if fehlend is not None and p.kwh * p.preise[fehlend] < p.basis:
                p.fehlt, p.fehlt_ziel = p.basis - p.kwh * p.preise[fehlend], fehlend
            zeile = self.je_cpo[p.cpo].setdefault((p.schluessel, p.karte.id if p.karte else None), CpoZeile())
            zeile.wahl += p.wahl
            zeile.fehlt += p.fehlt
            zeile.posten.append(p)
        for zeilen in self.je_cpo.values():
            for zeile in zeilen.values():
                zeile.wahl, zeile.fehlt = _cent(zeile.wahl), _cent(zeile.fehlt)

        gruppen: dict[tuple, list[Posten]] = defaultdict(list)
        for p in self.alle:
            if p.wahl > 0:
                wer = p.fahrer.id if p.art == "person" else (p.art, p.fahrzeug.id if p.fahrzeug else None)
                gruppen[(wer, p.msp, p.wahl_ziel)].append(p)
        for (_, msp_bisher, ziel), liste in gruppen.items():
            p0 = liste[0]
            teile = _teile([(p, p.wahl, p.kosten) for p in liste], preis_von=lambda p: p.preise[p.wahl_ziel])
            self.massnahmen.append(Massnahme("wahl", _wer(p0), p0.fahrer, p0.fahrzeug, msp_bisher, ziel,
                                        gewinn=_cent(sum((p.wahl for p in liste), NULL)), teile=teile,
                                        filter=_filter(p0, teile, p0.msp_id)))

    def regeln_ableiten(self) -> None:
        """Regeln für alle: Stufe 1 je CPO, Stromart und Ziel-MSP."""
        self.regeln: dict[tuple, Regel] = {}
        for p in self.alle:
            if p.wahl > 0:
                r = self.regeln.setdefault((p.cpo, p.stromart, p.wahl_ziel),
                                      Regel(p.cpo, p.stromart, p.wahl_ziel, p.preise[p.wahl_ziel]))
                r.gewinn += p.wahl
                r.kwh += p.kwh
                r.anzahl += p.anzahl
                r.wer[_wer(p)] = r.wer.get(_wer(p), NULL) + p.wahl
                r.msp_bisher.add(p.msp)
        for r in self.regeln.values():
            r.gewinn = _cent(r.gewinn)
            r.wer = {w: _cent(b) for w, b in sorted(r.wer.items(), key=lambda e: -e[1])}

    def _bewegliche_karten(self) -> None:
        """Karten, die umgehängt oder gekündigt werden dürfen: aktiv, keine Gastkarte, nicht fürs private Laden."""
        privat = {kz.karte.id for kz in self.a.karten if kz.summe.kwh_privat > 0}
        self.gebuehren_karte = {kz.karte.id: kz.summe.gebuehren for kz in self.a.karten}
        self.beweglich = {kz.karte.id: kz.karte for kz in self.a.karten
                     if kz.karte.aktiv and not kz.karte.ist_gastkarte and kz.karte.id not in privat
                     and kz.karte.msp.standard_ladeart != Ladeart.privat}
        # Karten, die laut Stufe 1 jemand nutzen soll (einzige Karte des Ziel-MSP im Posten), bleiben, wo sie sind –
        # sonst widerspräche „Karte umhängen/kündigen“ der Empfehlung „andere Karte nehmen“
        self.vergeben: set[int] = {next(iter(p.verfuegbar[p.wahl_ziel])) for p in self.alle
                              if p.wahl > 0 and len(p.verfuegbar[p.wahl_ziel]) == 1}

    def _ohne_karte(self, karte_id: int, msp: str, ausser_fahrer: int | None = None):
        """Mehrkosten, wenn die Karte wegfällt: (Summe, [(Posten, Mehrkosten, Kosten vorher)]); None, wenn ein Posten
        dann keine verwendbare Karte mehr hätte."""
        summe, eintraege = NULL, []
        for q in self.karte_posten.get(karte_id, ()):
            if karte_id not in q.verfuegbar.get(msp, ()) or (
                    ausser_fahrer is not None and q.art == "person" and q.fahrer.id == ausser_fahrer):
                continue
            rest = q.msps() if len(q.verfuegbar[msp] - {karte_id}) else q.msps() - {msp}
            neu = q.kosten_mit(rest)
            if neu is None:
                return None
            if neu > q.basis:
                summe += neu - q.basis
                eintraege.append((q, neu - q.basis, q.basis))
        return summe, eintraege

    def _karte_entfernen(self, karte_id: int, msp: str, ausser_fahrer: int | None = None) -> None:
        for q in self.karte_posten.get(karte_id, ()):
            if ausser_fahrer is not None and q.art == "person" and q.fahrer.id == ausser_fahrer:
                continue
            q.verfuegbar[msp].discard(karte_id)
            q.basis = q.kosten_mit(q.msps())

    def _msps_heute(self, fid: int) -> set[str]:
        """MSP, deren Karte die Person zum Ende des Zeitraums (bzw. heute) schon hat – persönlich oder im Fahrzeug:
        dafür ist „Karte ausgeben“ schon erledigt."""
        msps = {zo.ladekarte.msp.name for zo in self.je_fahrer.get(fid, ()) if _gilt(zo, self.stand)}
        if (fz := fahrzeug_von_fahrer_am(self.db, fid, self.stand)) is not None:
            msps |= {zo.ladekarte.msp.name for zo in self.je_fahrzeug.get(fz.id, ()) if _gilt(zo, self.stand)}
        return msps

    def _gewinne(self, fid: int, msp: str):
        eintraege = []
        for p in self.je_person[fid]:
            if msp in p.preise and msp != p.msp and msp not in p.msps():
                g = p.basis - p.kwh * p.preise[msp]
                if g > 0:
                    eintraege.append((p, g, p.basis))
        return eintraege

    def _bester_vorschlag(self):
        bester = None
        for fid, liste in self.je_person.items():
            for msp in {m for p in liste for m in p.preise} - self.schon_da[fid]:
                eintraege = self._gewinne(fid, msp)
                gewinn = sum((g for _, g, _ in eintraege), NULL)
                if gewinn <= 0:
                    continue
                gebuehr = self.grundgebuehr_monat[msp] * self.monate if msp in self.grundgebuehr_monat else None
                neu = (gewinn - (gebuehr or NULL), None, None)
                umhaengen = None
                for k in self.karten_je_msp.get(msp, ()):
                    if k.id in self.vergeben or self._inhaber_fahrer(k.id) == fid:
                        continue
                    weg = self._ohne_karte(k.id, msp, ausser_fahrer=fid)
                    if weg is not None and (umhaengen is None or weg[0] < umhaengen[1][0]
                                            or (weg[0] == umhaengen[1][0] and k.kennung < umhaengen[0].kennung)):
                        umhaengen = (k, weg)
                kandidat = (fid, msp, eintraege, gewinn, gebuehr, umhaengen)
                netto = max(neu[0], gewinn - umhaengen[1][0] if umhaengen else neu[0])
                if netto > 0 and (bester is None or netto > bester[0]):
                    bester = (netto, kandidat)
        return bester[1] if bester else None

    def karten_verteilen(self) -> None:
        """Stufe 2: Karte ausgeben, umhängen oder freie Karte zuweisen (gierig, nur eindeutige Personen)."""
        self._bewegliche_karten()
        self.grundgebuehr_monat = grundgebuehren_je_monat(self.db, self.a.zeitraum.bis)
        self.je_person: dict[int, list[Posten]] = defaultdict(list)
        for p in self.alle:
            if p.art == "person":
                self.je_person[p.fahrer.id].append(p)
        self.karten_je_msp: dict[str, list[Ladekarte]] = defaultdict(list)
        for k in self.beweglich.values():
            self.karten_je_msp[k.msp.name].append(k)
        self.schon_da = {fid: self._msps_heute(fid) for fid in self.je_person}

        while (vorschlag := self._bester_vorschlag()) is not None:
            fid, msp, eintraege, gewinn, gebuehr, umhaengen = vorschlag
            p0 = eintraege[0][0]
            teile = _teile(eintraege, preis_von=lambda p, msp=msp: p.preise[msp])
            netto_neu = gewinn - (gebuehr or NULL)
            if umhaengen is not None and gewinn - umhaengen[1][0] >= netto_neu:
                k, (verlust, verlust_eintraege) = umhaengen
                bisher = self._inhaber(k.id)
                m = Massnahme("umhaengen" if bisher else "zuweisen", _wer(p0), p0.fahrer, msp_ziel=msp, karte=k,
                              inhaber=bisher, gewinn=_cent(gewinn), verlust=_cent(verlust), teile=teile,
                              verlust_teile=_teile(verlust_eintraege, wer_von=_wer),
                              alternative=("neue Karte: Grundgebühr " + (_geld(gebuehr) if gebuehr is not None else "unbekannt")
                                           + f", netto {_geld(_cent(netto_neu))}"),
                              filter=_filter(p0, teile))
                self._karte_entfernen(k.id, msp, ausser_fahrer=fid)
                self.vergeben.add(k.id)
                neue_id = k.id
            else:
                alternative = None
                if umhaengen is not None:
                    k, (verlust, _) = umhaengen
                    alternative = (f"{k.bezeichnung or k.kennung} von {self._inhaber(k.id) or 'niemandem'} umhängen: Mehrkosten "
                                   f"dort {_geld(_cent(verlust))}, netto {_geld(_cent(gewinn - verlust))}")
                m = Massnahme("neu", _wer(p0), p0.fahrer, msp_ziel=msp, gewinn=_cent(gewinn),
                              gebuehr=_cent(gebuehr) if gebuehr is not None else None, teile=teile,
                              alternative=alternative, filter=_filter(p0, teile))
                neue_id = NEU
            self.massnahmen.append(m)
            for p in self.je_person[fid]:  # die Karte steht der Person ab jetzt bei allen ihren Ladungen zur Verfügung
                p.verfuegbar[msp].add(neue_id)
                p.basis = p.kosten_mit(p.msps())
                if neue_id != NEU:
                    self.karte_posten[neue_id].append(p)

    def karten_kuendigen(self) -> None:
        """Stufe 3: Karte kündigen (gierig)."""
        while True:
            bester = None
            for k in self.beweglich.values():
                gebuehr = self.gebuehren_karte.get(k.id, NULL)
                if k.id in self.vergeben or gebuehr <= 0:
                    continue
                weg = self._ohne_karte(k.id, k.msp.name)
                if weg is None:
                    continue
                netto = gebuehr - weg[0]
                if netto > 0 and (bester is None or netto > bester[0]):
                    bester = (netto, k, gebuehr, weg)
            if bester is None:
                break
            _, k, gebuehr, (verlust, verlust_eintraege) = bester
            self.massnahmen.append(Massnahme("kuendigen", self._inhaber(k.id) or "nicht zugeordnet", msp_bisher=k.msp.name, karte=k,
                                        inhaber=self._inhaber(k.id), verlust=_cent(verlust), gebuehr=_cent(gebuehr),
                                        verlust_teile=_teile(verlust_eintraege, wer_von=_wer),
                                        filter=[("ladekarte_id", str(k.id))]))
            self._karte_entfernen(k.id, k.msp.name)
            self.vergeben.add(k.id)

    def ergebnis(self) -> Sparpotenzial:
        # Nicht gezählt: fehlende Karten bei Ladungen ohne eindeutige Person
        ohne_person = _cent(sum((p.fehlt for p in self.alle if p.art != "person"), NULL))
        self.massnahmen.sort(key=lambda m: (-m.netto, m.wer.lower(), m.titel))
        return Sparpotenzial(
            zeitraum=self.a.zeitraum, massnahmen=self.massnahmen,
            regeln=sorted(self.regeln.values(), key=lambda r: (-r.gewinn, r.cpo or "~")),
            oeffentliche_kosten=sum((d.summe.kosten for d in self.a.cpo_personen.values()), NULL),
            ladungen=sum(p.anzahl for p in self.alle), monate=self.monate, ohne_person=ohne_person,
            grundgebuehren={m: self.grundgebuehr_monat.get(m) for m in sorted({m for p in self.alle for m in p.preise})},
            je_cpo=dict(self.je_cpo))
