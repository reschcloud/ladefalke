# Architecture Decision Records

Grundsätzliche Entscheidungen mit Begründung und verworfenen Alternativen – eine Datei je Entscheidung (siehe
[0001](0001-adrs-einfuehren.md)). Wie die App sich verhält, beschreibt [SPEC.md](../../SPEC.md); hier steht, *warum*.

Neue Entscheidung: [template.md](template.md) kopieren (ab 0030 auf Englisch, siehe [0030](0030-reschcloud-standard.md)), nächste Nummer vergeben, unten eintragen. Angenommene ADRs
nicht umschreiben – ändert sich die Entscheidung, ein neues ADR anlegen und das alte auf „ersetzt durch NNNN“ setzen.

| Nr. | Entscheidung | Status | Entschieden |
|---|---|---|---|
| [0001](0001-adrs-einfuehren.md) | Entscheidungen als ADRs festhalten | angenommen | 26.11.2026 |
| [0002](0002-serverseitige-oberflaeche.md) | Serverseitig gerenderte Oberfläche statt Single-Page-App | angenommen | Projektbeginn |
| [0003](0003-decimal-fuer-betraege.md) | Geldbeträge und kWh als Decimal, nie float | angenommen | Projektbeginn |
| [0004](0004-tatsaechliche-kosten.md) | Tatsächliche Kosten statt reiner Nettobeträge | angenommen, teilweise ersetzt durch 0025 | 23.11.2026 |
| [0005](0005-parser-als-module.md) | Parser als unabhängige Module, der Kern kennt keine Anbieter | angenommen | Projektbeginn |
| [0006](0006-fahrzeug-beim-import-speichern.md) | Fahrzeug beim Import speichern statt bei jeder Abfrage auflösen | angenommen | Projektbeginn |
| [0007](0007-zuordnungsperioden.md) | Zuordnungsperioden inklusiv, Überlappung per Datenbank verboten | angenommen | Projektbeginn |
| [0008](0008-stichtag-ladebeginn.md) | Stichtag ist fest der Ladebeginn | angenommen | 11/2026 |
| [0009](0009-dubletten-ohne-kwh.md) | Dublettenerkennung ohne kWh | angenommen | 04.11.2026 |
| [0010](0010-kwh-schaetzung-ladeprofil.md) | kWh-Schätzung aus dem Ladeprofil, Obergrenze 95. Perzentil | angenommen | 04.11.2026 |
| [0011](0011-ac-dc-herkunftskette.md) | AC/DC ohne Rechnungsangabe über eine feste Vorrangkette | ersetzt durch 0038 | 25.11.2026 |
| [0012](0012-gaeste-und-grundgebuehren.md) | Gäste als eigener Topf, kartenbezogene Grundgebühren aufs Fahrzeug | angenommen | 04.11.2026 |
| [0013](0013-topliste-bayesscher-preis.md) | Topliste nach Fahrer:innen mit kWh-gewichtetem Preis | angenommen | 05.11.2026 |
| [0014](0014-karten-ohne-fremddienste.md) | Verortung und Karten ohne externe Dienste | angenommen | 11/2026 |
| [0015](0015-internet-nur-laden.md) | Die App darf aus dem Internet laden, aber keine Daten senden | ersetzt durch 0022 | 24.11.2026 |
| [0016](0016-erster-admin-ohne-env.md) | Erster Admin ohne dauerhaftes Passwort in `.env` | angenommen | 24.11.2026 |
| [0017](0017-rollen-serverseitig.md) | Rollen serverseitig durchsetzen, in der Oberfläche kennzeichnen | angenommen | 04.11.2026 |
| [0018](0018-aenderungsprotokoll-after-flush.md) | Änderungsprotokoll zentral beim Speichern | angenommen | 11/2026 |
| [0019](0019-ohne-dienstwagen.md) | „Ohne Dienstwagen“ als Zeitraum, Ersatzfahrzeuge als echte Fahrzeuge | angenommen | 24.11.2026 |
| [0020](0020-import-zurueckstellen.md) | Import-Vorschauen zurückstellen statt verwerfen | angenommen | 25.11.2026 |
| [0021](0021-oeffentliches-repo-ohne-echte-daten.md) | Öffentliches Repository ohne echte Daten | angenommen | 18.11.2026 |
| [0022](0022-grundsatz-internetzugriff.md) | Grundsatz Internetzugriff: Browser nur von der App, Server lädt ohne Personenbezug | angenommen | 26.11.2026 |
| [0023](0023-lizenz-eupl.md) | EUPL-1.2 statt AGPL-3.0-or-later | angenommen | 30.11.2026 |
| [0024](0024-schnitt-nur-monate-mit-daten.md) | Ø pro Monat und Auto über Fahrzeugmonate mit Ladungen | angenommen | 30.11.2026 |
| [0025](0025-vorsteuer-je-unternehmen.md) | Vorsteuerabzug je Unternehmen statt je Fahrzeug | angenommen | 01.12.2026 |
| [0026](0026-zurueck-laedt-neu.md) | „Zurück“ lädt die Seite neu statt aus dem htmx-Zwischenspeicher | angenommen | 02.12.2026 |
| [0027](0027-hervorheben-nur-maus-seitenweit.md) | Hervorheben in Diagrammen seitenweit und nur per Maus | angenommen | 03.12.2026 |
| [0028](0028-schnitt-nur-vollstaendige-monate.md) | Ø pro Monat nur über vollständige Monate | angenommen | 04.12.2026 |
| [0029](0029-sparpotenzial-als-massnahmen.md) | Sparpotenzial als Maßnahmen je Person statt je CPO | angenommen | 09.12.2026 |
| [0030](0030-reschcloud-standard.md) | Follow the reschcloud project standard 1.0, with recorded deviations | accepted | 09.12.2026 |
| [0031](0031-setup-sh-contract.md) | Install, update and roll back with the shared setup.sh | accepted | 09.12.2026 |
| [0032](0032-update-check.md) | Update check: daily, only releases with an image, switchable in the UI and in .env | accepted | 09.12.2026 |
| [0033](0033-design-principles.md) | Follow the shared design principles, with Pico.css as the base | accepted | 09.12.2026 |
| [0034](0034-evidence-log-and-policy-versions.md) | Licence checks and fleet policy acknowledgements as an evidence log, resets as events | accepted | 10.12.2026 |
| [0035](0035-http-protection-and-sessions.md) | Protect uploads, responses and logins inside the app, sessions end with the password | accepted | 23.12.2026 |
| [0036](0036-restore-atomic-self-contained-backup.md) | Restore atomically, pause mail afterwards, and make `setup.sh backup` self-contained (amends 0031) | accepted | 23.12.2026 |
| [0037](0037-assign-sessions-to-guests.md) | Assign single sessions to the guests by hand (amends 0012) | accepted | 23.12.2026 |
| [0038](0038-msp-default-before-power.md) | AC/DC without invoice data: provider default before average power (supersedes 0011) | accepted | 23.12.2026 |
| [0039](0039-stay-signed-in-per-device.md) | Stay signed in per device with a revocable token (amends 0035) | accepted | 26.12.2026 |
