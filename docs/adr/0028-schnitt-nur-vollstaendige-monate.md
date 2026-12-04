# 0028 – Ø pro Monat nur über vollständige Monate statt über alle Monate mit Ladungen

- **Status:** angenommen
- **Entschieden:** 04.12.2026

## Kontext

Seit [ADR 0024](0024-schnitt-nur-monate-mit-daten.md) zählen für „Ø … pro Monat und Auto“ die Fahrzeugmonate mit
Ladungen. Fehlt in einem Monat aber eine Rechnung (Lücke laut Vollständigkeitsprüfung), hat das Fahrzeug dort oft
trotzdem Ladungen – nur zu wenige. Der Monat zählt dann voll im Teiler, bringt aber zu wenig Kosten und kWh mit, und
der Schnitt wird zu klein. Ebenso der laufende Monat, dessen Rechnungen erst im Folgemonat kommen.

## Entscheidung

Für alle „Ø pro Monat“-Werte (je Monat und Auto, je Fahrzeug, je Fahrer:in, auch im Fahrer:innen-Report) zählen nur
Monate, die laut Vollständigkeitsprüfung vollständig sind (Status „ok“) – nicht „fehlt“ und nicht der laufende Monat
(„offen“). Zähler und Teiler werden gleich gefiltert: Kosten, kWh und Ladevorgänge (samt Gebühren des Fahrzeugs) nur
aus diesen Monaten. Innerhalb davon gilt weiter ADR 0024 (nur Monate mit Ladungen, je Fahrzeug).

## Verworfene Alternativen

- Laufenden Monat weiter anteilig zählen – er ist per Definition noch unvollständig und drückt den Schnitt.
- Nur den Teiler filtern – Kosten unvollständiger Monate würden durch weniger Monate geteilt, der Schnitt zu groß.
- Nur die Flotten-Kachel umstellen – die Einzelseiten zeigten dann einen anderen Maßstab als das Dashboard.

## Folgen

Für den laufenden Monat und für Zeiträume ohne vollständigen Monat entfällt die Ø-Zeile. Die Auswertung führt die
Vollständigkeitsprüfung jetzt selbst aus (Dashboard und Zusammenfassung verwenden dieses Ergebnis); wo kein Schnitt
gebraucht wird (Vergleichszeiträume, Monatsdiagramme, Flottenbilanz, Versand), wird sie mit
`auswerten(…, mit_vollstaendigkeit=False)` übersprungen. Gebühren in Monaten ohne Ladungen fließen nicht mehr in den
Schnitt ein.
