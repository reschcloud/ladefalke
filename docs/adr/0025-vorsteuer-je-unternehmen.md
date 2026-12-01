# 0025 – Vorsteuerabzug je Unternehmen statt je Fahrzeug

- **Status:** angenommen
- **Entschieden:** 01.12.2026

## Kontext

[ADR 0004](0004-tatsaechliche-kosten.md) hat den Vorsteuerabzug auf inländische USt. je Fahrzeug in Prozent
festgelegt, begründet mit der österreichischen Luxustangente. Die Luxustangente begrenzt aber nur den Vorsteuerabzug
aus Anschaffung bzw. Leasing eines E-Autos. Auf den Ladestrom wirkt sie nicht, und Anschaffung oder Leasing kommen in
der App nicht vor. Was den Abzug auf Ladekosten und Gebühren tatsächlich mindert, hängt in Österreich, Deutschland und
der Schweiz am Unternehmen: Kleinunternehmerregelung bzw. fehlende MWST-Pflicht (kein Abzug) oder teils steuerbefreite
Umsätze (Abzug nach Vorsteuerschlüssel). Privatnutzung mindert in allen drei Ländern nicht die Vorsteuer, sondern wird
auf der Ausgangsseite erfasst (Eigenverbrauch, unentgeltliche Wertabgabe, Privatanteil, Sachbezug) und liegt außerhalb
der App.

## Entscheidung

- Ein einziger Vorsteuerabzug in Prozent für das ganze Unternehmen (Einstellungen), gültig für jede inländische USt.
  und Reverse Charge – mit und ohne Fahrzeug.
- Kein Wert je Fahrzeug, auch nicht als optionale Übersteuerung.
- Der Rest von ADR 0004 (tatsächliche Kosten, ausländische USt. voll, gespeicherte Spalte `kosten`) gilt unverändert.

## Verworfene Alternativen

- Wert je Fahrzeug beibehalten – fachlich falsch begründet und für Ladestrom ohne realistischen Anwendungsfall.
- Unternehmenswert mit optionaler Übersteuerung je Fahrzeug – kein realistischer Fall, nur zusätzliche Fehlerquelle.
- Anschaffungskosten je Fahrzeug erfassen und den Abzug daraus berechnen – die Luxustangente betrifft den Ladestrom
  nicht.

## Folgen

Die Kosten hängen nur noch von den Einstellungen ab (Land des Unternehmens, Vorsteuerabzug, Steuersätze), nicht mehr
vom Fahrzeug; eine geänderte Fahrzeugzuordnung ändert die Kosten eines Ladevorgangs nicht mehr. Migration 0040 löscht
die Spalte `fahrzeug.vorsteuer_prozent`; abweichende Werte je Fahrzeug gehen dabei verloren (CHANGELOG).
