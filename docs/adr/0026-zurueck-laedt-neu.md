# 0026 – „Zurück“ lädt die Seite neu statt aus dem htmx-Zwischenspeicher

- **Status:** angenommen
- **Entschieden:** 02.12.2026

## Kontext

Die App wechselt Seiten über htmx (`hx-boost`). htmx merkt sich beim Verlassen einer Seite deren Inhalt und zeigt ihn
bei „Zurück“ wieder an, ohne den Server zu fragen. Springt man z. B. aus den Aufgaben zu einer Fahrer:in, behebt
dort den offenen Punkt und geht zurück, stehen die Aufgaben im alten Stand da – der erledigte Punkt ist noch offen.
Außerdem legte jedes Speichern einen eigenen Verlaufseintrag an (Weiterleitung auf dieselbe Seite), sodass „Zurück“
danach zwei Schritte brauchte.

## Entscheidung

htmx führt keinen Zwischenspeicher für den Verlauf (`historyCacheSize: 0`); bei „Zurück“ und „Vor“ wird die Seite
vollständig neu geladen (`refreshOnHistoryMiss: true`). Führt eine Antwort auf dieselbe Adresse wie die aktuelle
Seite, ersetzt sie deren Verlaufseintrag, statt einen neuen anzulegen.

## Verworfene Alternativen

- Zwischenspeicher behalten – schnell, zeigt aber nach Änderungen veraltete Zahlen und offene Punkte.
- Zwischenspeicher aus, Seite per htmx nachladen statt neu – die Skripte der Seite (Karten, Formularprüfungen) liefen
  dabei nicht zuverlässig neu an.
- Nach dem Speichern automatisch zur Ausgangsseite zurück – passt nicht überall (oft will man auf der Seite
  weiterarbeiten); die gezielten Rücksprünge über `zurueck` bleiben davon unberührt.

## Folgen

„Zurück“ zeigt immer den aktuellen Stand, ist aber ein vollständiger Seitenaufruf (der Seiten-Cache des Servers
fängt das bei unveränderten Daten ab).
