# 0027 – Hervorheben in Diagrammen seitenweit und nur per Maus

- **Status:** angenommen
- **Entschieden:** 03.12.2026

## Kontext

Auf dem Dashboard stehen mehrere Diagramme mit denselben Farben für dieselben Reihen (z. B. eine Person in
„€/kWh je Fahrer:in“ und „Ladekosten je Fahrer:in“). Beim Überfahren einer Farbe sollen die zugehörigen Elemente
hervorgehoben werden. Offen war, ob das nur im überfahrenen Diagramm oder auf der ganzen Seite gilt und ob es auch
per Tastatur oder Tippen bedienbar sein muss.

## Entscheidung

Das Hervorheben gilt für alle Diagramme der Seite: Elemente mit gleichem Schlüssel (`data-hl`, Gruppe und Farbe)
werden gemeinsam hervorgehoben, die übrigen abgeblendet. Bedient wird es nur per Maus; es ist eine Lesehilfe, alle
Werte stehen weiterhin in Tooltips und in „Als Tabelle“.

## Verworfene Alternativen

- Nur im überfahrenen Diagramm – der Zusammenhang zwischen den Diagrammen (gleiche Person) bliebe unsichtbar.
- Zusätzlich Tastatur (Fokus auf Legendeneinträgen) und Tippen (Antippen hält die Hervorhebung) – mehr Aufwand und
  Konflikte mit den Links in Legende und Balken; derzeit nicht gewünscht.

## Folgen

Neue Diagramme mit Farb-Reihen brauchen `data-hl` mit passendem Gruppenpräfix, sonst nehmen sie nicht teil.
Gleiche Gruppe heißt gleiche Reihe – Diagramme mit eigener Farbzuordnung bekommen eine eigene Gruppe. Auf
Touch-Geräten gibt es kein Hervorheben.
