# Ladefalke – Der elektrische Fuhrpark im Blick

Webanwendung zur Erfassung und Auswertung der Ladevorgänge der Firmenflotte – selbst betrieben, mit Docker.
Spezifikation: [SPEC.md](SPEC.md). Entscheidungen mit Begründung: [docs/adr/](docs/adr/README.md).

| Dashboard | Ladevorgänge | Auswertungen |
|---|---|---|
| [![Dashboard mit Kennzahlen, Verteilung auf Fahrer:innen, MSP und CPO sowie Heatmap](docs/screenshots/dashboard.webp)](docs/screenshots/dashboard.webp) | [![Ladevorgänge mit Filtern, Karte nach Preis und Liste](docs/screenshots/ladevorgaenge.webp)](docs/screenshots/ladevorgaenge.webp) | [![Auswertungen mit Gesamtübersicht, öffentlichem DC-Laden und Topliste](docs/screenshots/auswertungen.webp)](docs/screenshots/auswertungen.webp) |

## Schnellstart

Ein Linux-Server oder eine VM (amd64 oder arm64, etwa 2 GB RAM); fehlt Docker, installiert das Skript es nach
Rückfrage mit (Einzelheiten: [Voraussetzungen](#voraussetzungen)).

```sh
curl -fsSL https://raw.githubusercontent.com/reschcloud/ladefalke/main/setup.sh | sh
```

`setup.sh` legt den Ordner `ladefalke` an (im leeren Ordner installiert es direkt dort), holt das neueste Release,
legt `.env` mit **zufällig erzeugten** Passwörtern und Schlüsseln an, fragt nach dem Namen des Servers für das
HTTPS-Zertifikat, startet die App und legt den ersten Admin an. Am Ende zeigt es Adresse, Admin-Zugang und
Backup-Passwort an – **das Admin-Passwort wird nur dieses eine Mal angezeigt** (es steht nicht in `.env`), **das
Backup-Passwort sicher aufbewahren**, ohne lassen sich Sicherungen nicht wiederherstellen.

Die App läuft dann unter **https://\<server\>:8000** – mit selbst signiertem Zertifikat, der Browser fragt beim ersten
Aufruf einmal nach. Mit dem angezeigten Admin-Zugang anmelden, das Passwort unter „Mein Konto“ ändern und unter
„Einstellungen“ das Nötige einrichten (z. B. E-Mail für Reports). Weitere Benutzer:innen legt ein Admin unter
„Benutzer:innen“ an. Die Postleitzahlen für die Karte lädt die App selbst.

## Update

Im Installationsordner:

```sh
./setup.sh update
```

Gibt es ein neues Release, zeigt die App neben der Version „Update auf … verfügbar“ (Footer bzw. Seitenleiste;
Einzelheiten unter Einstellungen → System; sie sieht einmal täglich nach). Das Skript zeigt, was beim Update zu
beachten ist, fragt nach, legt eine Sicherung an und startet die neue Version. Wird sie nicht bereit, bietet es an,
auf die vorige Version samt Daten zurückzugehen – jederzeit auch mit `./setup.sh rollback`.
Einzelheiten: [Update im Detail](#update-im-detail).

## Funktionen

- **Rechnungen einlesen** der Ladekarten-Anbieter (MSP) und der eigenen Wallboxen – das Format wird am Inhalt
  erkannt, Dubletten werden erkannt, Ladevorgänge den Fahrzeugen, Karten und Personen zugeordnet.
- **Dashboard, Ladevorgänge und Auswertungen** mit Kennzahlen, Heatmap und Karte nach Preis (ohne Kartendienste von
  Dritten), je Person, Fahrzeug, MSP und CPO.
- **Sparpotenzial** als Rangliste konkreter Maßnahmen, **PDF-Reports** zum Herunterladen und per Mail, auf Wunsch
  die gesparten Tankkosten.
- **Rollen** (Admin, Operator, Viewer), Änderungsprotokoll, **verschlüsselte Sicherungen** mit Zeitplan.

### Unterstützte Rechnungsformate

Das Format wird beim Hochladen am Dateiinhalt erkannt (Parser unter `app/parsers/`, je Format ein Modul).

| MSP | Datei | Besonderheiten |
|---|---|---|
| Standort (eigene Wallboxen) | has.to.be CSV | keine Kosten in der Datei → kWh × Strompreis (Vorbelegung beim MSP, zuletzt verwendeter Preis); Karte über `CardLabel`, Gäste über `GAST` + Referenz |
| Wien Energie | PDF | Zeittarife ohne kWh → kWh geschätzt (aus den Ladedaten je Fahrzeug bzw. Flotte); Brutto → netto exakt auf Rechnungssumme |
| DCS / BMW Charging | PDF | Teilrechnung je Land; Karte = Vertragsnummer; Uhrzeiten älterer Rechnungen in UTC → Wiener Zeit, neuere in Ortszeit; USt. je Teilrechnung (ausländisch oder Reverse Charge) |
| LINZ AG | PDF | Grundgebühr (Sammelposition) wird auf die Karten der Rechnung aufgeteilt |
| Salzburg AG | PDF oder CSV | Transaktionsnummer als externe ID; CSV-Export („Stromladen_Beleg“) mit USt. je Vorgang, Grundgebühren dort nicht je Karte aufgeschlüsselt (→ Gebühr ohne Karte; besser das PDF) |
| EnBW mobility+ | PDF oder CSV | eine Rechnung je Land und Monat; Transaktions-ID als externe ID; USt. des Rechnungslands (CSV: Brutto − Netto je Position) |
| Shell Recharge | PDF | je Karte (eMA-ID) eine Tabelle; Betreiber aus der EVSE-ID; USt. laut Spezifikation |
| Elli / Cupra Charging („Easy Charging“) | PDF | Monatsübersicht (keine Rechnung); Text über PDFium; keine Uhrzeiten; Karte = Kontoinhaber:in; Netto je Land, abgestimmt auf die ausgewiesene MwSt |

Gespeichert werden je Posten Nettobetrag und USt. laut Rechnung; angezeigt werden tatsächliche Kosten (netto plus nicht
abziehbare USt., siehe Einstellungen → Kosten und Umsatzsteuer). Tests laufen gegen anonymisierte Auszüge in `tests/fixtures/`
und zusätzlich gegen echte Dateien in `samples/`, falls vorhanden.

Neue Formate: siehe [Parser hinzufügen oder entfernen](#parser-hinzufügen-oder-entfernen).

### Benutzer:innen und Rollen

Konten verwaltet die App selbst (Passwörter als scrypt-Hash); in `.env` steht kein Admin-Passwort. Weitere
Benutzer:innen legt ein Admin unter „Benutzer:innen“ (Menü rechts) an:

| Rolle | Darf |
|---|---|
| Admin | alles, auch Einstellungen ändern und Benutzerverwaltung |
| Operator | alles außer Einstellungen und MSP ändern sowie Benutzerverwaltung |
| Viewer | nur lesen (inkl. Exporte und Originaldokumente) |

#### Admin-Zugang

- **Erster Admin:** `setup.sh` legt ihn nach dem Start an und zeigt das Passwort einmal an. Ohne `setup.sh` (oder mit
  `--no-start`) zeigt die App beim ersten Aufruf statt der Anmeldung „Ersten Admin anlegen“ – wer die Seite zuerst
  abschickt, wird Admin, deshalb gleich nach der Installation erledigen. Die Seite ist zu, sobald es ein Konto gibt.
- **Notfall** (kein Admin mehr, Passwort vergessen) – auf dem Server im Installationsordner:

  ```sh
  docker compose exec app python -m werkzeuge.admin [benutzername]
  ```

  legt das Konto als aktiven Admin an bzw. macht ein vorhandenes Konto wieder zum aktiven Admin, mit neuem
  Zufallspasswort (wird angezeigt; ohne Angabe: „admin“). Im Protokoll steht „System“.
- **Frühere Installationen** hatten `ADMIN_USER`/`ADMIN_PASSWORD` in `.env` (nur für den allerersten Start
  gebraucht). `./setup.sh update` entfernt die Zeilen beim nächsten Update, sobald es Konten gibt; bis dahin weist
  Einstellungen → System darauf hin. Vorgeben lässt sich der erste Admin weiterhin so (danach wieder entfernen).

Mit „Auf diesem Gerät angemeldet bleiben“ entfällt die tägliche Anmeldung: Sie gilt, bis das Gerät 60 Tage nicht
verwendet wird. Benutzerverwaltung und Sicherungen fragen dort trotzdem nach dem Passwort. Verlorenes Gerät: unter
„Mein Konto → Angemeldete Geräte“ abmelden, oder ein Admin setzt ein neues Passwort (meldet überall ab).

Passwort und Theme ändert jede:r unter „Mein Konto“. Löschen geht erst nach dem Deaktivieren (nie das eigene
Konto); der letzte aktive Admin lässt sich weder herabstufen noch deaktivieren.

## Konfiguration

Alle Einstellungen des Servers stehen in `.env`; [`.env.example`](.env.example) erklärt jede. Nach einer Änderung:
`docker compose up -d`. Fachliche Einstellungen (Kosten, Reports, Mail, Backup-Zeitplan …) macht ein Admin in der
App unter „Einstellungen“.

| Variable | Standard | Bedeutung |
|---|---|---|
| `LADEFALKE_VERSION` | setzt `setup.sh` | installiertes Release – nur über `./setup.sh update` bzw. `rollback` ändern |
| `APP_PORT` | `8000` | Port der App |
| `TLS`, `TLS_NAMEN` | `an`, leer | HTTPS direkt in der App bzw. `aus` hinter einem Reverse Proxy; Namen für das Zertifikat |
| `BACKUP_PASSWORT` | setzt `setup.sh` | verschlüsselt alle Sicherungen – sicher aufbewahren |
| `INSTALLATION_NAME` | leer | Bezeichnung, z. B. Firmenname: neben dem Logo (App, Anmeldung, PDF-Reports; höchstens 30 Zeichen), im Browser-Tab, im Mail-Betreff und in Dateinamen der Downloads |
| `LADEFALKE_UPDATE_CHECK` | `true` | täglich auf GitHub nach neuen Versionen sehen (sendet keine Daten); zusätzlich abschaltbar unter Einstellungen → System |
| `TZ` | `Europe/Vienna` | Zeitzone |
| `BACKUP_VOR_UPDATE` | `an` | Sicherung vor Datenbank-Migrationen beim Start |
| `QUELLTEXT_URL` | GitHub | Link „Quelltext“ im Footer (siehe [Lizenz](#lizenz)) |

Eigene Ergänzungen zu `compose.yaml` (z. B. anderer Port-Bind, zusätzliche Mounts) gehören in eine eigene
`compose.override.yaml` im Installationsordner – `compose.yaml` ersetzt das Update.

### HTTPS und Reverse Proxy

**Ohne Proxy (Standard, `TLS=an`):** Die App spricht direkt HTTPS. Beim ersten Start erzeugt sie ein
selbstsigniertes Zertifikat (10 Jahre gültig) in `data/tls/` für `localhost`, `127.0.0.1` und die Namen/IP-Adressen
aus `TLS_NAMEN` (z. B. `TLS_NAMEN=ladefalke.firma.lan 192.168.1.20`). Es bleibt über Neustarts erhalten, damit die
Ausnahme im Browser gültig bleibt. Neu erzeugen, z. B. nach einem Tippfehler beim Servernamen: in `.env` `TLS_NAMEN`
korrigieren, `data/tls/cert.pem` und `key.pem` löschen, dann `docker compose up -d`. Ungültige Angaben (z. B. mit
Umlaut) überspringt die App mit einer Warnung im Log. Ein eigenes Zertifikat:
`cert.pem` und `key.pem` (PEM, Schlüssel unverschlüsselt) nach `data/tls/` legen. Reines HTTP auf diesem Port wird
nicht beantwortet.

**Hinter einem Reverse Proxy (Echtbetrieb, `TLS=aus`):** Die App spricht HTTP auf Port 8000; der Proxy übernimmt
HTTPS und reicht `X-Forwarded-For`/`X-Forwarded-Proto` durch. `FORWARDED_ALLOW_IPS` auf die Adresse des Proxys
setzen (Standard `*` – damit kann ein Gerät, das die App direkt erreicht, eine falsche Adresse vortäuschen und die
Anmeldebremse umgehen; ohne `X-Forwarded-For` gelten alle Zugriffe als eine Adresse), den Port in `compose.yaml` am besten nur an den Proxy bzw. `127.0.0.1` binden. Beispiel nginx:

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 50m;  # Rechnungs-PDFs
}
```

Das Sitzungs-Cookie wird nur über HTTPS gesendet (`COOKIE_SECURE=true`); nur für einen reinen HTTP-Testbetrieb
ohne Proxy auf `false` setzen.

## Betrieb

### Voraussetzungen

- Ein **Linux-Server oder eine VM** (z. B. Debian, Ubuntu, Fedora) mit **x86-64-** (amd64) oder **ARM-64-Prozessor**
  (arm64, z. B. Raspberry Pi 4/5 mit 64-Bit-System); Docker lädt automatisch das passende Image. Andere
  Architekturen gehen nur mit selbst gebautem Image (siehe [Entwicklung](#entwicklung)).
- **Docker Engine mit Compose-Plugin** – oder Podman mit Compose. Fehlt Docker, bietet `setup.sh` an, es über das
  offizielle Skript von get.docker.com zu installieren (braucht root bzw. sudo).
- **Normaler Benutzer genügt:** `setup.sh` prüft selbst, ob sudo nötig ist – zum Installieren oder Starten von
  Docker und, wenn der Benutzer nicht in der Gruppe `docker` ist, für Docker selbst – sagt vorher, wofür, und fragt
  das Passwort einmal ab. Gehört eine bestehende Installation root, bietet es an, sich mit sudo neu zu starten.
- Etwa **2 GB RAM** und **5 GB Speicher** (mehr, je nach Menge der Rechnungen und Sicherungen).
- **Internetzugang**: bei der Installation für das Image; im Betrieb holt die App Postleitzahlen (GeoNames), auf
  Wunsch Spritpreise und sieht nach neuen Versionen – gesendet werden dabei keine Daten (siehe
  [Geodaten](#geodaten-karte-verortung-der-ladeorte)). Ohne Internet geht es auch, mit ein paar Handgriffen.
- Erreichbarkeit im Netz über **Port 8000** (änderbar mit `APP_PORT`); für den Echtbetrieb am besten hinter einem
  Reverse Proxy mit eigenem Zertifikat (siehe [HTTPS und Reverse Proxy](#https-und-reverse-proxy)).

### Befehle

Im Installationsordner:

```sh
./setup.sh status          # Container, Zustand, installierte und neueste Version
./setup.sh update [X.Y.Z]  # auf das neueste bzw. ein bestimmtes Release
./setup.sh rollback        # vorige Version mit den Daten von vor dem letzten Update
./setup.sh backup          # vollständige Sicherung in einer Datei (Daten, .env, compose.yaml) nach backups/
./setup.sh help
# Optionen: --yes (keine Rückfragen, z. B. per Cron), --no-start (nur einrichten)
```

Ältere Fassungen des Skripts hatten deutsche Optionen; `--ja`, `--update [X.Y.Z]` und `--ohne-start` funktionieren
weiter. Ohne Befehl installiert `./setup.sh` bzw. bietet ein Update an (ohne Terminal, z. B. per Cron, nur mit
`--yes`).

### Installation im Detail

`setup.sh` prüft selbst, ob sudo nötig ist (Docker installieren oder starten, Zugriff auf Docker ohne Gruppe `docker`),
sagt vorher, wofür, und fragt das Passwort einmal ab; gehört eine bestehende Installation root, bietet es an, sich
mit sudo neu zu starten. Den Servernamen prüft es und lässt ihn bestätigen. Liegt noch eine Datenbank aus einem
früheren Versuch ohne zugehörige `.env` herum, fragt es, ob sie gelöscht werden soll (ihr Passwort wäre sonst
unbekannt). Startet die App nicht, bricht es das Warten ab und zeigt den Grund.

Installiert wird immer ein **Release** (siehe [docs/release-notes/](docs/release-notes/)) als fertiges Image aus der
GitHub Container Registry (`ghcr.io/reschcloud/ladefalke`); auf dem Server braucht es nur `compose.yaml` und `.env`.
Optionen beim Aufruf über `curl` hinter `sh -s --` angeben, Einstellungen davor, z. B. ein bestimmtes Release ohne
Rückfragen:
`curl -fsSL https://raw.githubusercontent.com/reschcloud/ladefalke/main/setup.sh | LADEFALKE_VERSION=X.Y.Z TLS_NAMEN=server.firma.lan sh -s -- install --yes`;
nur einrichten, nicht starten: `--no-start`.

Von Hand ohne Skript:

```sh
mkdir ladefalke && cd ladefalke
V=vX.Y.Z                            # gewünschtes Release
curl -fsSLO https://raw.githubusercontent.com/reschcloud/ladefalke/$V/compose.yaml
curl -fsSL https://raw.githubusercontent.com/reschcloud/ladefalke/$V/.env.example -o .env
nano .env                           # jedes „change-me“ ersetzen, LADEFALKE_VERSION und BACKUP_PASSWORT setzen, ggf. TLS=aus
mkdir -p data/uploads data/backups data/tls data/geo
docker compose up -d                # lädt das Image und startet
docker compose ps                   # app „healthy“ = App antwortet und erreicht die Datenbank
                                    # dann im Browser: „Ersten Admin anlegen“
```

Umzug bzw. Neuaufbau mit Daten: danach eine Sicherung einspielen (siehe [Backup und Umzug](#backup-und-umzug)) – mit
dem `BACKUP_PASSWORT` der Sicherung. Andere Prozessorarchitektur als amd64/arm64 oder eigene Änderungen: Image selbst
bauen (siehe [Entwicklung](#entwicklung)); Updates dann per git, nicht mit `setup.sh`.

### Update im Detail

`./setup.sh update` (oder gezielt `./setup.sh update X.Y.Z`):

1. ermittelt das neueste Release, dessen Image schon veröffentlicht ist, und zeigt „Beim Update beachten“ aller
   übersprungenen Versionen; fragt nach (ohne Terminal nur mit `--yes`);
2. legt eine Sicherung an: App-Sicherung (Datenbank und Originaldateien, in `data/backups/`) plus `.env` und
   `compose.yaml` in `backups/pre-update-v<alt>-<zeit>.tar.gz`;
3. holt `compose.yaml` und `.env.example` des Release, ergänzt neue Einträge in `.env` (vorhandene Werte bleiben),
   setzt `LADEFALKE_VERSION` und erneuert sich selbst;
4. startet mit dem neuen Image und wartet, bis die App bereit ist; wird sie es nicht, bietet es den Rollback an.

Ältere Versionen lehnt es ab – dafür gibt es `./setup.sh rollback`. Fehlt das Skript im Installationsordner:
`curl -fsSL https://raw.githubusercontent.com/reschcloud/ladefalke/main/setup.sh -o setup.sh && chmod +x setup.sh`.

**Von Hand:** In den [Release-Notes](docs/release-notes/) „Beim Update beachten“ lesen (z. B. ob `compose.yaml` oder
`.env` neue Einträge brauchen; eine geänderte `compose.yaml` holen mit
`curl -fsSLO https://raw.githubusercontent.com/reschcloud/ladefalke/vX.Y.Z/compose.yaml`), in `.env`
`LADEFALKE_VERSION` setzen, dann:

```sh
docker compose pull && docker compose up -d
docker compose logs -f app          # Sicherung/Migration verfolgen, bis die App läuft
```

**Datenbank-Migrationen** laufen beim Start automatisch (`start.sh`). Stehen welche an, legt die App **vorher eine
Sicherung** an (`ladefalke-backup-…-update.tar.gz`, Art „vor Update“; wird nie automatisch gelöscht). Schlägt diese
Sicherung fehl, migriert und startet die App nicht (Meldung im Log) – abschaltbar mit `BACKUP_VOR_UPDATE=aus` in
`.env`. Startet die App nach einer fehlgeschlagenen Migration immer wieder neu, entsteht keine weitere Sicherung.
PostgreSQL führt Schemaänderungen in einer Transaktion aus: Schlägt eine Migration fehl, bleibt die Datenbank auf dem
alten Stand; die Ursache steht in `docker compose logs app`.

### Zurück auf ein älteres Release

`./setup.sh rollback` stellt die Version und die Daten von vor dem letzten Update wieder her (vorher sichert es den
aktuellen Stand). Von Hand:

Verlässlich ist nur: altes Release starten und die Sicherung von vor dem Update einspielen. In `.env`
`LADEFALKE_VERSION` auf die alte Version setzen (selbst gebaut: `git checkout v1.0.1 && docker compose build app`),
dann:

```sh
docker compose pull app
docker compose stop app             # die alte App startet ohnehin nicht, solange die Datenbank neuer ist
docker compose run --rm app python -m werkzeuge.backup liste
docker compose run --rm -it app python -m werkzeuge.backup wiederherstellen \
  /data/backups/<…-update.tar.gz.enc> --ueberschreiben
docker compose up -d
```

Alles, was nach dem Update erfasst wurde, ist danach weg – vorher als CSV exportieren oder nach dem Rückschritt neu
importieren.

### Backup und Umzug

Einstellungen → **Backup** (Aktionen nur für Admins): „Jetzt sichern“, Liste mit Herunterladen und Löschen,
Zeitplan (aus / täglich / wöchentlich, Uhrzeit, wie viele automatische Sicherungen behalten werden; manuelle
bleiben, bis man sie löscht). Ablage: `data/backups/` (Volume).

Eine Sicherung (`ladefalke-backup-JJJJ-MM-TT_HHMMSS[-auto].tar.gz`) enthält die **ganze Datenbank** (Daten,
Einstellungen, Benutzer:innen mit Passwort-Hashes, eingespielte Postleitzahlen), die **Originaldateien** aus
`data/uploads/`, eine **Kopie der Parser** und ein Manifest (Datum, App-Version, Datenbankstand, Parser mit
Prüfsumme, Anzahlen). Nicht enthalten und für einen Umzug nicht nötig: `.env`, GeoNames-Rohdaten, TLS-Zertifikat.

**Verschlüsselung:** Ist `BACKUP_PASSWORT` in `.env` gesetzt, werden alle Sicherungen damit verschlüsselt
(AES-256-GCM, Endung `.enc`). Das Passwort sicher aufbewahren – ohne ist die Sicherung wertlos. Ohne Passwort sind
Sicherungen unverschlüsselt (Warnung in den Einstellungen); sie enthalten Personendaten. Achtung, falls `data/` in
einem Sync-Ordner liegt: Die Sicherungen werden dann mit synchronisiert.

Per Kommando:

```sh
docker compose exec app python -m werkzeuge.backup erstellen
docker compose exec app python -m werkzeuge.backup liste
```

**Wiederherstellen / Umziehen** (bewusst nur per Kommando – ersetzt Datenbank und Originaldateien):

1. Neue Installation einrichten (siehe [Schnellstart](#schnellstart)).
2. Sicherungsdatei nach `data/backups/` kopieren.
3. ```sh
   docker compose exec -it app python -m werkzeuge.backup wiederherstellen /data/backups/<datei> --ueberschreiben
   docker compose restart app
   ```

Das Kommando fragt bei verschlüsselten Sicherungen nach dem Passwort (oder nimmt `BACKUP_PASSWORT`), lehnt
Sicherungen einer neueren App-Version ab, hebt ältere per Migration an und meldet Parser, die in der Sicherung
vorkommen, hier aber fehlen oder einen anderen Stand haben. Deren Kopien legt es neben die Sicherung
(`<datei>_parser/`); übernommen werden sie nur von Hand (nach `app/parsers/` kopieren, Image neu bauen) – Code aus
einer Sicherung wird nie automatisch geladen. Ohne `--ueberschreiben` verweigert es das Einspielen in eine
Datenbank, die schon Ladevorgänge enthält. Danach gelten die Benutzer:innen aus der Sicherung.

Vor dem Einspielen sichert das Kommando den bisherigen Stand (`…-vorher.tar.gz`, wird nie automatisch gelöscht;
`--ohne-sicherung` schaltet das ab). Schlägt das Einspielen fehl, bleiben Datenbank und Originaldateien, wie sie
waren. Danach ist der **automatische Mail-Versand pausiert**, damit schon verschickte Reports nicht noch einmal
hinausgehen: unter Einstellungen → „Versand fortsetzen“.

**Alles in einer Datei:** `./setup.sh backup` legt `backups/ladefalke-<zeit>.tar.gz` an – mit App-Sicherung, `.env` und
`compose.yaml`. Achtung: `.env` enthält alle Passwörter, auch das der Sicherung; die Datei also geschützt aufbewahren.
Für einen Umzug auspacken (`tar xzf`), die enthaltene `ladefalke-backup-…` wie oben einspielen und `BACKUP_PASSWORT`
aus der enthaltenen `.env` verwenden. Die Archive `pre-update-…` enthalten die App-Sicherung nicht, sie nennen sie nur.

**Bestand prüfen:** `docker compose exec app python -m werkzeuge.importe_pruefen` sucht nach doppelt importierten
Gebühren und Ladevorgängen sowie nach falsch gebuchten Positionen (liest nur, ändert nichts).

### Geodaten (Karte, Verortung der Ladeorte)

Was die App selbst aus dem Internet holt – es werden dabei keine Daten gesendet, alles abschaltbar:

- **Postleitzahlen** von GeoNames (Lizenz CC-BY 4.0, © GeoNames, https://www.geonames.org/) für die Verortung der
  Ladeorte: beim ersten Start, nach jedem Update und einmal im Monat (`allCountries.zip` von download.geonames.org,
  nur europäische Länder werden eingespielt), danach werden alle Ladeorte neu verortet. Stand und „Jetzt
  aktualisieren“ unter Einstellungen → System. Schlägt der Download fehl, bleibt der bisherige Stand; neuer Versuch
  am nächsten Tag.
- **Neue Versionen**: einmal täglich die Versions-Tags auf GitHub (Einstellungen → System).
- **Spritpreise** aus dem EU Weekly Oil Bulletin, wöchentlich, nur mit eingeschalteter Schätzung der gesparten
  Tankkosten (Einstellungen → Auswertungen → Gesparte Tankkosten; energy.ec.europa.eu).

Dazu, was man selbst einrichtet: Mail-Versand und Syslog.

**Ohne Internet:** `allCountries.zip` (https://download.geonames.org/export/zip/allCountries.zip) nach `data/geo/`
legen – geht der Download nicht, nimmt die App diese Datei (oder ein entpacktes `allCountries.txt`). Sofort
einspielen: Einstellungen → System → „Jetzt aktualisieren“ oder
`docker compose run --rm app python -m app.services.geokodierung`. `data/geo` wird nur lesend eingebunden und nie
committet. Spritpreise lassen sich als Datei hochladen.

Die Heatmap im Dashboard braucht keine Kartenkacheln: Leaflet und Leaflet.heat liegen unter `app/static/leaflet/`,
die Grenzen (Natural Earth, gemeinfrei) vereinfacht in `app/static/geo/basiskarte.js`. Neu erzeugen nur bei Bedarf,
aus `ne_50m_admin_0_countries.geojson`, `ne_10m_admin_1_states_provinces.geojson` und
`ne_10m_populated_places.geojson` (https://github.com/nvkelso/natural-earth-vector, Ordner `geojson`) sowie
`cities5000.txt` von GeoNames (https://download.geonames.org/export/dump/cities5000.zip, entpackt):

```
python3 werkzeuge/basiskarte.py data/geo/ne_50m_admin_0_countries.geojson \
  data/geo/ne_10m_admin_1_states_provinces.geojson data/geo/ne_10m_populated_places.geojson \
  data/geo/cities5000.txt app/static/geo/basiskarte.js
```

Straßen, Flüsse, Seen und das schattierte Relief (`app/static/geo/details.json`, `relief.jpg`) erzeugt
`werkzeuge/kartendetails.py` (braucht Pillow und numpy) aus den Natural-Earth-Dateien `ne_10m_roads`,
`ne_10m_rivers_lake_centerlines`, `ne_10m_rivers_europe`, `ne_10m_lakes`, `ne_10m_lakes_europe` (GeoJSON, wie oben)
und dem Raster https://naciscdn.org/naturalearth/10m/raster/SR_HR.zip (entpackt nach `sr_hr/`):

```
python3 werkzeuge/kartendetails.py data/geo/natural_earth app/static/geo
```

### PostgreSQL-Hauptversion wechseln (z. B. 16 → 17)

Das App-Image enthält die PostgreSQL-Werkzeuge für Sicherungen in der Version der Datenbank (`pg_dump` 16 zu
`postgres:16`). Ein `pg_dump` kann keine neuere Server-Version sichern – die Datenbank daher **nie allein** auf eine
neue Hauptversion stellen. Der Wechsel kommt als Ladefalke-Release (Hauptversion, z. B. 2.0.0) mit Image und
`compose.yaml` für die neue PostgreSQL-Version; die Release-Notes beschreiben ihn. Ablauf dann, weil sich das
Datenverzeichnis einer Hauptversion nicht mit der nächsten öffnen lässt:

1. Mit der bisherigen Version eine Sicherung erstellen
   (`docker compose exec app python -m werkzeuge.backup erstellen`) und auf ein anderes System kopieren.
2. `compose.yaml` des neuen Release holen (neues PostgreSQL-Image, neuer Volume-Name, z. B. `pgdata17`) und in `.env`
   `LADEFALKE_VERSION` setzen. Das alte Volume `ladefalke_pgdata` bleibt unberührt – das ist der Rückweg.
3. `docker compose pull && docker compose up -d` – startet mit leerer Datenbank.
4. Sicherung einspielen (siehe [Backup und Umzug](#backup-und-umzug)). Läuft alles, kann das alte Volume später mit
   `docker volume rm ladefalke_pgdata` weg.

Selbst gebaut gilt dasselbe: `postgres:` in `compose.yaml` und `postgresql-client-…` im `Dockerfile` immer gemeinsam
ändern.

### Datenschutz

`samples/`, `data/` und `.env` enthalten echte Personendaten bzw. Zugangsdaten und werden
nie committet (siehe `.gitignore`).

## Entwicklung

Anweisungen für Entwicklung und Coding-Agents: [AGENTS.md](AGENTS.md); Entscheidungen mit Begründung:
[docs/adr/](docs/adr/README.md).

```sh
git clone https://github.com/reschcloud/ladefalke.git && cd ladefalke
./setup.sh install --no-start       # legt .env mit Zufallswerten an
echo "COMPOSE_FILE=compose.yaml:compose.dev.yaml" >> .env
docker compose up --build
```

Mit `compose.dev.yaml` enthält das Image die Testwerkzeuge, und die Beispieldateien aus `samples/` werden
eingebunden. Beim Start laufen die Datenbank-Migrationen automatisch. Mit Podman: `podman compose up --build` (bzw.
`podman-compose`); Bind-Mounts sind für SELinux (Fedora) mit `:Z` gekennzeichnet.

| Zweck | Befehl |
|---|---|
| Tests (nur mit `compose.dev.yaml`) | `docker compose run --rm --build app pytest` |
| Migration | `docker compose run --rm app alembic upgrade head` |
| Neue Migration | `docker compose run --rm -v ./alembic/versions:/app/alembic/versions:Z app alembic revision -m "…"` |
| Lizenzangaben prüfen | `reuse lint` |

Die Tests legen im Datenbank-Container eine eigene Datenbank `<POSTGRES_DB>_test` an und löschen sie danach wieder;
die Produktivdaten bleiben unberührt. Ein selbst gebautes Image trägt den Namen des fertigen – Updates dann mit
`git fetch --tags && git checkout vX.Y.Z && docker compose up -d --build`, nicht mit `docker compose pull`.

### Parser hinzufügen oder entfernen

Der Kern der App kennt keine konkreten Anbieter – alles Anbieterspezifische steht im jeweiligen Parser.

**Hinzufügen:** ein Modul `app/parsers/<name>.py` mit einer Unterklasse von `basis.Parser` anlegen:

```python
class NeuerParser(Parser):
    key = "neuer_anbieter"           # eindeutig, wird am MSP gespeichert
    name = "Neuer Anbieter (PDF)"    # erscheint in Auswahl und Formatliste
    msp_name = "Neuer Anbieter"      # optional: Name des automatisch angelegten MSP
    standard_ladeart = "oeffentlich" # optional: Vorbelegung des MSP („privat“ für eigene Wallboxen)
    abrechnung_je_karte = False      # optional: Rechnung je Ladekarte (Vollständigkeitsprüfung)
    standardland = None              # optional: ISO-Land, wenn die Rechnung keines nennt
    liefert_evse = True              # optional: False, wenn der Ladepunkt keine EVSE-ID ist

    def erkennen(self, pfad): ...    # True, wenn die Datei zu diesem Format passt (am Inhalt)
    def parsen(self, pfad): ...      # liefert basis.Ergebnis (Rechnung, Vorgänge, Gebühren, Warnungen)
```

Dazu ein pytest-Test gegen eine anonymisierte Fixture in `tests/fixtures/`. Echte Rechnungen in `samples/` prüft
`tests/test_parser_samples.py` ohne weiteres Zutun: jede muss von genau einem Parser erkannt und fehlerfrei gelesen
werden. Nach dem Neustart wird der Parser
automatisch gefunden und bekommt einen eigenen MSP – keine Migration, keine Änderung am Kern.

**Deaktivieren** (ohne etwas zu löschen): Stammdaten → MSP → „Parser aktiv“ ausschalten (nur Admin). Die App tut
dann, als gäbe es den Parser nicht; importierte Daten bleiben.

**Entfernen:** das Modul löschen und neu starten. Die MSP-Liste warnt dann „Parser fehlt“; die Daten bleiben
vollständig. Ist der Parser am MSP deaktiviert, lässt sich dort die Verknüpfung entfernen (der MSP bleibt).

### Release

Versionen nach `HAUPT.NEBEN.FIX`: FIX = nur Fehlerbehebungen, NEBEN = neue Funktionen (Update ohne Zutun),
HAUPT = beim Update ist etwas von Hand zu tun (z. B. neue Pflichtangabe in `.env`). Migrationen allein machen noch
keine Hauptversion.

1. Tests grün (`docker compose run --rm --build app pytest`).
2. Release-Notes `docs/release-notes/vX.Y.Z.md` schreiben (Titel `# Ladefalke X.Y.Z – TT.MM.JJJJ`, Abschnitte
   `## Neu`, `## Geändert`, `## Behoben` nach Bedarf und immer `## Beim Update beachten` – „Nichts.“, wenn nichts).
3. `./scripts/release.sh X.Y.Z` – setzt die Version in `.env.example` und die Rückfall-Version in `setup.sh`,
   erzeugt [CHANGELOG.md](CHANGELOG.md) neu, committet, legt einen **einfachen** Tag an (ohne `-a`, damit die
   Versionsanzeige ihn auch beim Selbstbauen erkennt) und pusht nach Rückfrage.
4. Der Tag startet [.github/workflows/release.yml](.github/workflows/release.yml): CI, dann das Image
   `ghcr.io/reschcloud/ladefalke` für amd64 und arm64 (Tags `X.Y.Z`, `X.Y`, `X`, `latest`), zuletzt das GitHub-Release
   mit den Release-Notes und der Update-Anleitung aus [.github/release-update.md](.github/release-update.md). Erst dann
   sehen App und `setup.sh` das neue Release. Beim ersten Mal unter GitHub → Packages → ladefalke → Package settings
   die Sichtbarkeit auf „Public“ stellen, falls das Image nicht öffentlich ist.

### Abhängigkeiten aktualisieren

Das Image installiert feste Versionen aus `requirements-lock.txt` (Entwicklung: `requirements-dev-lock.txt`); so baut jeder
Server dieselben Bibliotheken wie getestet. Direkte Abhängigkeiten stehen in `requirements.txt` bzw.
`requirements-dev.txt`. Aktualisieren (z. B. für Sicherheitsupdates):

```sh
sh werkzeuge/abhaengigkeiten_sperren.sh   # löst neu auf und schreibt beide Lock-Dateien
docker compose run --rm --build app pytest
```

Danach die Lock-Dateien committen – mit dem nächsten Release erreichen sie die Server.

**Automatische Prüfungen auf GitHub:**
- **Dependabot** ([.github/dependabot.yml](.github/dependabot.yml)) schlägt wöchentlich Updates als Pull Request vor:
  Python-Pakete (kleinere Updates gesammelt in einem PR), Basis-Image, PostgreSQL in `compose.yaml` (ohne
  Hauptversionen – Wechsel nur über die Sicherung, siehe oben) und monatlich die GitHub Actions.
- **CI** ([.github/workflows/ci.yml](.github/workflows/ci.yml)) führt bei jedem Push auf `main` und
  jedem Pull Request die Tests, `reuse lint` und `shellcheck` aus und prüft die festen Versionen mit `pip-audit` auf bekannte Sicherheitslücken –
  diese Prüfung zusätzlich jeden Montag, auch ohne Änderungen. Ein Dependabot-PR mit grüner Prüfung kann
  übernommen werden; es wird erst mit dem nächsten Release ausgeliefert.

## Lizenz

Ladefalke ist freie Software unter der **Europäischen Lizenz für freie Software, Version 1.2**
(EUPL-1.2, *Licensed under the EUPL*, siehe [LICENSE](LICENSE); die EUPL gilt in allen EU-Amtssprachen gleichermaßen,
deutsche Fassung: https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32017D0863). Du darfst Ladefalke nutzen,
verändern und weitergeben; veränderte Versionen müssen wieder unter der EUPL (oder einer der im Anhang der EUPL
genannten kompatiblen Lizenzen, wenn sie mit Code unter dieser Lizenz verbunden werden) und mit Quelltext
weitergegeben werden. Ohne jede Gewährleistung. Releases bis v1.17.2 stehen weiter unter der AGPL-3.0-or-later.

**Betrieb einer veränderten Version:** Als Weitergabe zählt bei der EUPL auch, die App anderen über das Netz
bereitzustellen – wer eine veränderte Version für andere betreibt, muss angeben, wo deren Quelltext zu finden ist.
Dafür steht im Footer der Link „Quelltext“; in `.env` mit `QUELLTEXT_URL` auf den eigenen Quelltext zeigen lassen.
Für den unveränderten Einsatz (auch intern in einer Firma) ist nichts zu tun.

Mitgelieferte Fremdbestandteile (Leaflet, htmx, Pico CSS, Material Design Icons, Kartendaten von Natural Earth und
GeoNames) behalten ihre Lizenzen: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
