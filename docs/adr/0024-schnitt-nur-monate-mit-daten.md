# 0024 – Ø pro Monat und Auto über Fahrzeugmonate mit Ladungen statt über alle Monate

- **Status:** angenommen
- **Entschieden:** 30.11.2026

## Kontext

„Ø … pro Monat und Auto“ teilte die Summe der Fahrzeuge durch die Monate des Zeitraums bis heute und durch die Zahl
der Fahrzeuge mit Ladungen. Liegen nur für einen Teil des Zeitraums Daten vor (Import erst ab einem späteren Monat,
Fahrzeug erst im Laufe des Jahres dazugekommen oder abgegeben), wurde der Schnitt dadurch künstlich klein.

## Entscheidung

Geteilt wird durch die Monate mit Ladungen: je Fahrzeug zählen nur die Monate (Stichtag Ladebeginn), in denen es
geladen hat; der Teiler ist die Summe dieser Fahrzeugmonate. Bei einer Person oder einem Fahrzeug („Ø pro Monat“)
zählen deren Monate mit Ladungen. Angebrochene Monate (laufender Monat, freier Zeitraum) zählen weiter anteilig.

## Verworfene Alternativen

- Monate mit Daten der ganzen Flotte × Fahrzeuge – ein spät hinzugekommenes Fahrzeug drückt den Schnitt weiterhin.
- Gebühren als „Daten“ mitzählen – eine Grundgebühr ohne Ladung macht einen Monat nicht aussagekräftig.

## Folgen

Ein Monat ohne Ladungen eines Fahrzeugs (Urlaub, Werkstatt) senkt den Schnitt nicht mehr; der Wert beschreibt also
„Ø eines Monats, in dem geladen wurde“. Der Tooltip nennt die Fahrzeugmonate.
