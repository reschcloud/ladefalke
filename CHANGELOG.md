# Änderungen

Erzeugt aus [docs/release-notes/](docs/release-notes/) von `scripts/changelog.sh` – nicht von Hand ändern.
Versionen nach `HAUPT.NEBEN.FIX` (siehe README „Entwicklung → Release“). Je Release: was neu ist und was beim
Update von Hand zu tun ist. Updates selbst: README „Update“.

## v1.37.1 – 26.12.2026

### Geändert

- **Farben der Zeitleisten:** Die Balken haben jetzt die Farbe des jeweiligen Symbols: Fahrer:innen lila, Fahrzeuge
  blau, Ladekarten türkis. Das gilt für die Seiten von Fahrzeug, Fahrer:in und Ladekarte und für „Zuordnungen“. Im
  dunklen Theme ist die Schrift auf den Balken dunkel, damit sie gut lesbar bleibt.

### Beim Update beachten

Nichts.

## v1.37.0 – 26.12.2026

### Neu

- **Angemeldet bleiben:** Bei der Anmeldung lässt sich „Auf diesem Gerät angemeldet bleiben“ wählen. Dann entfällt die
  Anmeldung auf diesem Gerät, solange es mindestens alle 60 Tage verwendet wird. Das geht auch mit selbstsigniertem
  Zertifikat und beim Aufruf per IP-Adresse. Nur auf dem eigenen Gerät wählen, nicht auf gemeinsam genutzten.
- **Angemeldete Geräte:** „Mein Konto“ zeigt, auf welchen Geräten du angemeldet bleibst. Einzelne Geräte lassen sich
  dort abmelden, z. B. nach einem Verlust, oder mit „Überall sonst abmelden“ alle anderen auf einmal.
- **Passwort für heikle Aktionen:** Auf Geräten, die angemeldet bleiben, fragt die App vor der Benutzerverwaltung und
  vor dem Herunterladen oder Löschen von Sicherungen nach dem Passwort, wenn die letzte Eingabe über eine Stunde her ist.

### Beim Update beachten

Nichts.

## v1.36.0 – 23.12.2026

### Neu

- **Ladevorgänge den Gästen zuweisen:** Unter „Aufgaben → Einzelne Vorgänge“ und auf der Seite eines Ladevorgangs
  lässt sich statt eines Fahrzeugs „Gäste“ wählen, z. B. für Ladungen ohne Kennung. Sie zählen dann zu „Gäste“ und
  sind keine offene Aufgabe mehr.

### Geändert

- **AC/DC ohne Angabe der Rechnung:** Die Vorgabe des MSP geht jetzt vor der Ø-Leistung. Reihenfolge: Rechnung, manuell,
  CPO-Liste, Vorgabe des MSP, Ø-Leistung. Bereits importierte Ladevorgänge werden beim Update einmal neu bestimmt.
- **Import-Vorschau:** Die gewählte AC/DC-Vorgabe gilt für alle Ladevorgänge, die weder Rechnung noch CPO-Liste
  bestimmt; mit „nach Ø-Leistung“ entscheidet die Leistung.
- **Modell beim Kennzeichen:** In Auswahllisten, Filtern, Tabellen und Meldungen steht neben dem Kennzeichen auch das
  Modell.

### Behoben

- **Unplausible AC/DC-Angaben:** Lag die AC-Grenze unter der DC-Grenze, setzte die App eine Stromart, die sie sofort
  als unplausibel meldete. Solche Grenzen lassen sich nicht mehr speichern, und die Meldung zeigt die genaue Grenze.

### Beim Update beachten

Nichts zwingend. Empfohlen:

- Unter „Einstellungen → Import und Ladevorgänge“ prüfen, ob „AC unplausibel ab“ mindestens so hoch ist wie „DC
  unplausibel unter“ (Standard 12 und 10 kW). Sonst lassen sich die Einstellungen erst nach der Korrektur speichern.
- Vor dem Update: Hat ein MSP unter „Stammdaten“ eine AC/DC-Vorgabe, obwohl er beides anbietet, diese auf „keine
  Angabe“ stellen. Sonst gilt sie nach dem Update auch für Ladevorgänge, die bisher nach der Ø-Leistung bestimmt waren.

## v1.35.0 – 23.12.2026

Enthält auch alles aus 1.34.0: Diese Version wurde nicht als Image veröffentlicht, ihre Hinweise gelten mit.

### Neu

- **Nach der Anmeldung weiter:** War die Sitzung abgelaufen, geht es nach dem Anmelden auf der Seite weiter, auf der
  man war.
- **Bedienung per Tastatur:** Tabellen lassen sich auch mit Tab und Enter sortieren.

### Geändert

- **Lesbarkeit:** Hinweise, Statusfarben und Diagrammbeschriftungen haben mehr Kontrast, auch in den PDF-Reports.
- **Gastkarten:** Ihre Ladungen zählen überall zu „Gäste“, auch wenn ein Fahrzeug eingetragen ist. Von Hand lässt sich
  keines mehr eintragen.
- **Zuordnungen am Stichtag:** Hat eine inaktive Person oder ein inaktives Fahrzeug noch eine Karte, steht das jetzt
  im Report.
- **Vorgänge mit 0 kWh:** Sie zählen auch auf den Seiten der Fahrzeuge und Fahrer:innen nicht mehr als Ladevorgang;
  ihre Kosten bleiben enthalten.
- **Import:** Ein Storno oder eine Gutschrift mit der Kennung eines vorhandenen Vorgangs wird gemeldet.

### Behoben

- **Vollständigkeit:** Eine Rechnung ohne Abrechnungszeitraum lässt den Monat ihres Rechnungsdatums nicht mehr
  vollständig erscheinen.
- **Diagramme bei freiem Zeitraum:** Sie zeigen nur noch die gewählten Tage statt der ganzen Monate am Rand.
- **Export:** Texte aus Rechnungen werden in Excel nicht mehr als Formel ausgeführt. Zwei Export-Adressen zum
  Sparpotenzial führten zu einem Fehler.
- **Salzburg AG (CSV):** Dauer und Ende stimmen auch in der Nacht der Zeitumstellung.
- **DCS, EnBW, Shell Recharge:** Negative kWh werden gelesen; unerwartete Zahlenformate brechen den Import ab, statt
  falsche Beträge zu buchen.
- **Leseberechtigte:** In der Import-Vorschau sind jetzt alle Felder gesperrt.
- **Hintergrundaufgaben:** Hängt eine Aufgabe, etwa der Mailversand, laufen die übrigen weiter.
- **Sicherung vor dem Update:** Nach einem Rückschritt auf eine ältere Version wird beim nächsten Update neu
  gesichert, wenn sich inzwischen Daten geändert haben.

### Beim Update beachten

Nichts Zusätzliches. Wer von 1.33.1 oder älter kommt: bitte die Hinweise zu 1.34.0 lesen.

## v1.34.0 – 23.12.2026

### Neu

- **Sicherung in einer Datei:** `./setup.sh backup` packt jetzt auch die App-Sicherung (Datenbank und Rechnungen) in
  das Archiv. Es enthält außerdem `.env` mit allen Passwörtern – bitte geschützt aufbewahren.
- **Sicheres Wiederherstellen:** Vor dem Einspielen wird der bisherige Stand gesichert. Schlägt das Einspielen fehl,
  bleibt alles, wie es war. Danach ist der automatische Mail-Versand pausiert, damit nichts doppelt hinausgeht – ein
  Admin setzt ihn unter „Einstellungen“ fort.
- **Bestand prüfen:** `docker compose exec app python -m werkzeuge.importe_pruefen` sucht nach doppelt importierten
  oder falsch gebuchten Positionen (liest nur).
- **Schutz der Anmeldung:** Ein neues Passwort meldet alle anderen Geräte ab. Nach 10 Fehlversuchen ist die Anmeldung
  von dieser Adresse bis zu 15 Minuten gesperrt.

### Geändert

- **Hochladen:** Rechnungen nur noch als PDF oder CSV, höchstens 20 MB je Datei. Andere Dateitypen werden beim Öffnen
  heruntergeladen statt im Browser angezeigt.
- **Geschätzte USt.:** Das Zeichen ≈ steht jetzt überall, wo eine geschätzte Umsatzsteuer in den Kosten steckt.
- **Poolfahrzeuge:** Ladungen, die keiner Person eindeutig zuzurechnen sind, zählen auch in den Kennzahlen der
  Fahrer:innen-Seite und im PDF-Report nicht mehr mit – wie bisher schon in den Auswertungen.

### Behoben

- **Mail-Versand:** Ein Neustart oder Fehler mitten im Versand verschickt fertige Mails nicht noch einmal; ein Fehler
  bei einer Person hält die übrigen nicht auf. Ein hängender Mailserver legt die App nicht mehr still.
- **Salzburg AG:** Gebühren werden nicht mehr doppelt gebucht, wenn das PDF mehrere Rechnungen enthält und zusätzlich
  die CSV importiert wird.
- **Ignorierte Karten:** Wird eine beim Import ignorierte Karte später angelegt, gelten ihre Ladevorgänge beim nächsten
  Import nicht mehr als neu.
- **LINZ AG und EnBW:** Kann ein Ladevorgang nicht gelesen werden, bricht der Import ab oder warnt, statt ihn still als
  Gebühr oder mit 0 € zu buchen.
- **„Nach Ladekarte“:** Zwei Karten desselben Anbieters am selben Fahrzeug stehen getrennt in der Tabelle; bisher
  konnte eine fehlen.
- **Fuhrparkrichtlinie:** Der Report zeigt die Fassung, die tatsächlich bestätigt wurde.

### Beim Update beachten

Nichts zwingend. Empfohlen:

- Nach dem Update einmal den Bestand prüfen (Befehl oben), wenn Rechnungen von Salzburg AG, LINZ AG oder EnBW
  importiert wurden.
- Hinter einem Reverse Proxy `FORWARDED_ALLOW_IPS` in `.env` auf die Adresse des Proxys setzen, sonst lässt sich die
  Anmeldesperre umgehen.
- Ältere Archive aus `./setup.sh backup` enthalten weder Datenbank noch Rechnungen: einmal neu sichern.

## v1.33.1 – 17.12.2026

### Geändert

- Aktualisierte Abhängigkeiten (u. a. FastAPI, uvicorn, psycopg).

### Behoben

- **Import mit nur einer Datei:** Die Schrittanzeige zeigt unter „Prüfen und importieren“ keinen leeren
  Fortschrittsbalken und keinen Hinweistext mehr – Zähler und Balken erscheinen nur bei mehreren Dateien.

### Beim Update beachten

Nichts.

## v1.33.0 – 17.12.2026

### Neu

- **Fortschritt beim Import:** Der Schritt „Prüfen und importieren“ zeigt unter „Datei x von y“ einen
  Fortschrittsbalken – wie viele Dateien des Durchgangs schon erledigt sind.

### Geändert

- **Import-Vorschau aufgeräumt:** Die Blöcke tragen keine Nummern mehr; ist das Format erkannt, steht statt des
  Kastens „Format und Ladeart“ nur noch eine Zeile mit „Ändern“. Der Knopf heißt kurz „Importieren“ und steht über
  „Daten vollständig“; „Vorschau verwerfen“ und „Zurückstellen“ sitzen in derselben Kachel darunter. Die Miniatur
  der Rechnung ist größer.
- **Kürzere Meldungen:** „Rechnung importiert.“, „Rechnung zurückgestellt.“ bzw. „Vorschau verworfen.“ – der Hinweis
  „Weiter mit der nächsten Datei“ entfällt.
- **Gedrückt halten:** „Jetzt kontrolliert“ und „Kenntnis genommen“ unter „Aufgaben“ lösen schon nach 2 statt
  3 Sekunden aus.

### Behoben

- **DCS / BMW Charging:** Rechnungen im kompakten Layout (um 2024) ordnen alle Ladevorgänge wieder dem richtigen
  Vertrag zu. Bisher wurde eine Ladestation wie „AT*EBM*E30126*2“ als eigene Ladekarte gelesen, und die folgenden
  Vorgänge landeten dort. Ladestationen dieser Rechnungen werden jetzt vollständig erkannt.

### Beim Update beachten

Nichts. Wurde eine DCS-Rechnung von 2024 bereits mit falschen Karten importiert: Import löschen, Datei neu hochladen
und die fälschlich angelegten Ladekarten (Kennung wie eine Ladestation, z. B. „AT*EBM*…“) entfernen.

## v1.32.0 – 17.12.2026

### Neu

- **Fristen direkt erledigen:** Unter „Aufgaben“ steht bei jeder fälligen Führerscheinkontrolle der Knopf „Jetzt
  kontrolliert“, bei der Fuhrparkrichtlinie „Kenntnis genommen“. Er trägt den Nachweis mit heutigem Datum ein – wie
  auf der Seite der Person. Damit nichts versehentlich passiert, muss der Knopf 3 Sekunden gedrückt gehalten werden
  (Maus, Finger oder Leertaste/Enter); er füllt sich dabei, Loslassen bricht ab.

### Beim Update beachten

Nichts.

## v1.31.0 – 15.12.2026

### Neu

- **Pro CPO sortierbar:** Die Tabelle „Pro CPO“ unter Auswertungen lässt sich per Klick auf den Spaltenkopf nach
  CPO, Land, Ladevorgängen, kWh, Kosten oder Ø €/kWh sortieren. Die aufklappbare Vorschau bleibt beim jeweiligen CPO.
- **€/kWh öffentlich:** Unter der Kachel „Ø €/kWh“ steht klein der Ø Preis der öffentlichen Ladungen – im Dashboard,
  in den Auswertungen und auf den Seiten von Fahrzeugen und Fahrer:innen.

### Geändert

- Das Dashboard zeigt keinen Vergleich mit den Vorperioden mehr (Prozent-Abweichungen unter den Kacheln und
  Minuten-Vergleich bei der Ø Ladedauer DC). Die PDF-Reports enthalten den Vergleich weiterhin.

### Beim Update beachten

Nichts.

## v1.30.0 – 10.12.2026

### Neu

- **Fuhrparkrichtlinie:** Neues Fristen-Feature (Einstellungen → Aufgaben und Fristen), aufgebaut wie die
  Führerscheinkontrolle: Je Fahrer:in wird festgehalten, wann sie die Fuhrparkrichtlinie zur Kenntnis genommen hat;
  standardmäßig alle 6 Monate erneut (0 = nur bei einer neuen Fassung), Hinweis 30 Tage vorher. Offene
  Kenntnisnahmen erscheinen unter „Aufgaben“, in der Fahrer:innen-Liste, in der Fristen-Mail und im Report „Offene
  Aufgaben“.
- **Fassungen der Fuhrparkrichtlinie:** Die Richtlinie lässt sich als PDF in Fassungen hochladen. Beim Hochladen
  fragt Ladefalke, ob alle die neue Fassung erneut bestätigen müssen – dann werden die Kenntnisnahmen für alle
  zurückgesetzt, und bis zum Ende der Hinweisfrist sollten alle neu bestätigt haben. Zurücksetzen geht auch ohne neue
  Fassung („Für alle zurücksetzen“). Die bisherigen Kenntnisnahmen bleiben als Nachweis erhalten.
- **Nachweise je Fahrer:in:** Führerscheinkontrollen und Kenntnisnahmen werden jetzt als einzelne Einträge
  protokolliert – mit Datum, optionaler Notiz und wer sie wann erfasst hat. Auf der Seite der Fahrer:in steht dafür
  der neue Abschnitt „Nachweise“ mit dem Verlauf; falsch erfasste Einträge kann ein Admin entfernen.
- **Report „Führerschein und Fuhrparkrichtlinie“:** Unter „Reports“ als PDF (auch per Mail) und als CSV/XLSX: wann wer
  kontrolliert wurde bzw. welche Fassung zur Kenntnis genommen hat, dazu der Stand heute je Fahrer:in und die
  Fassungen der Richtlinie.

### Geändert

- Die letzte Führerscheinkontrolle wird nicht mehr im Formular der Fahrer:in überschrieben, sondern unter „Nachweise“
  als neue Kontrolle eingetragen. Fahrer:innen mit Nachweisen lassen sich nur noch deaktivieren, nicht löschen.

### Beim Update beachten

Nichts. Die bisher eingetragenen Daten der letzten Führerscheinkontrolle werden automatisch als erste Nachweise
übernommen.

## v1.29.1 – 10.12.2026

### Geändert

- Die Liter nicht verbrannten Kraftstoffs unter „CO₂e eingespart“ sind jetzt grob gerundet wie die gesparten
  Tankkosten (z. B. „≈ 130 l“ statt „≈ 133 l“) – es ist eine Schätzung.
- Aktualisierte Abhängigkeiten (u. a. FastAPI, SQLAlchemy, Uvicorn).

### Beim Update beachten

Nichts.

## v1.29.0 – 09.12.2026

### Neu

- **Nicht verbrannter Diesel:** Die Kachel „CO₂e eingespart“ (Dashboard, Auswertungen, Report „Flottenbilanz“) zeigt
  neben der Einsparung in kg bzw. Tonnen auch, wie viele Liter Diesel ein Verbrenner für dieselbe Strecke verbrannt
  hätte – gerechnet mit den Verbrauchswerten unter Einstellungen → „Vergleich mit Verbrennern“. Ist als Kraftstoff des
  Vergleichsfahrzeugs Euro-Super 95 gewählt, steht dort „Benzin“.

### Beim Update beachten

Nichts.

## v1.28.1 – 09.12.2026

### Behoben

- Beim selbst gebauten Image (Entwicklungs-Checkout, `docker compose up -d --build`) bleiben Sicherungen aus
  `backups/`, Zwischenstände von Updates (`*.before-update`), Datenbank-Dumps sowie Schlüssel- und Zertifikatsdateien
  jetzt sicher außen vor. Die veröffentlichten Images waren davon nicht betroffen.

### Beim Update beachten

- Nichts.

## v1.28.0 – 09.12.2026

### Neu

- **`setup.sh` mit Befehlen:** `./setup.sh update [X.Y.Z]`, `./setup.sh rollback`, `./setup.sh status`,
  `./setup.sh backup` und `./setup.sh help`. Vor jedem Update legt das Skript eine Sicherung an (App-Sicherung plus
  `.env` und `compose.yaml` in `backups/`); wird die neue Version nicht bereit, bietet es an, auf die vorige Version
  samt Daten zurückzugehen. Es bietet nur Releases an, deren Image schon veröffentlicht ist. Die bisherigen Aufrufe
  (`sh setup.sh --update`, `--ja`, `--ohne-start`) funktionieren weiter.
- **Update-Prüfung abschaltbar per `.env`:** `LADEFALKE_UPDATE_CHECK=false` schaltet das tägliche Nachsehen nach neuen
  Versionen ab, unabhängig von der Einstellung unter Einstellungen → System („Jetzt nachsehen“ geht weiterhin).
- **Release-Notes je Version** unter `docs/release-notes/`; `CHANGELOG.md` wird daraus erzeugt.
- **Lizenzangaben:** `THIRD_PARTY_NOTICES.md` nennt alle mitgelieferten Fremdbestandteile (Bibliotheken, Icons,
  Kartendaten) mit Lizenz; die Lizenztexte liegen unter `LICENSES/`.

### Geändert

- README neu gegliedert: Schnellstart, Update, Funktionen, Konfiguration, Betrieb, Entwicklung.
- Hinweise in der Oberfläche nennen `./setup.sh update` statt `sh setup.sh`.

### Beim Update beachten

- Nichts – das Update mit dem bisherigen `sh setup.sh` erneuert das Skript selbst.
- Danach einmal `chmod +x setup.sh` im Installationsordner, damit `./setup.sh …` geht (sonst `sh setup.sh …`).
- `./setup.sh rollback` braucht die Sicherung, die das neue Skript vor einem Update anlegt – es steht also erst ab dem
  nächsten Update zur Verfügung.

## v1.27.0 – 09.12.2026

### Neu

- **Sparpotenzial als eigener Menüpunkt.** Statt des Sparpotenzials je CPO zeigt die Seite „Sparpotenzial“ eine
  Rangliste der größten Einzelmaßnahmen über alle CPO hinweg: *andere Karte nehmen* (die Person hatte am Ladetag schon
  eine günstigere Karte), *Karte ausgeben* (abzüglich Grundgebühr), *Karte umhängen* (wenn eine andere Person sie besser
  nutzen kann – abzüglich der Mehrkosten bei der bisherigen), *freie Karte zuweisen* und *Karte kündigen*. Je Maßnahme
  Netto-Betrag, Hochrechnung pro Jahr und aufklappbare Rechnung je CPO und Stromart; Umschalter „Regeln für alle“
  („bei CPO X mit MSP Y laden“); Export als CSV/XLSX. Keine Ladung zählt doppelt, die Beträge lassen sich addieren.
  Preise kommen aus dem gewählten Zeitraum – bei kurzen Zeiträumen weist die Seite auf die dünne Datenlage hin.
- **Report „Sparmaßnahmen“.** Die zehn größten Maßnahmen als PDF, je mit Rechnung; zum Herunterladen und per Mail.

### Geändert

- **CPO-Detailseite:** Das Sparpotenzial ist getrennt in „eigene Karte“ und „Karte fehlt“ (brutto, ohne
  Grundgebühr), auch im Export.
- **Report „Karten und Preise je CPO“:** Die Tabelle der größten Sparpotenziale entfällt; die Maßnahmen stehen im
  neuen Report „Sparmaßnahmen“.

### Beim Update beachten

- nichts (die Datenbank-Migration läuft beim Start automatisch).

## v1.26.0 – 07.12.2026

### Neu

- **Vollständigkeit in Prozent.** Die Zeile im Dashboard zeigt jetzt „Daten zu x % vollständig – Lücken in n von
  m Monaten“. x ist der Anteil der vorhandenen an den erwarteten Einträgen (je MSP und Monat, bei Abrechnung je
  Ladekarte je Karte), abgerundet – eine einzelne Lücke ergibt nie „100 %“. Hinweise und der laufende Monat zählen
  nicht. Tooltip und aufgeklappter Text nennen die Zahlen („5 von 6 erwarteten Einträgen“).

### Geändert

- **Keine rote Leiste mehr für Admins.** Die dünne rote Leiste am oberen Fensterrand, die angemeldete Admins
  kennzeichnete, entfällt.

### Beim Update beachten

- nichts.

## v1.25.1 – 07.12.2026

### Geändert

- **Installationsbezeichnung neben dem Logo.** Das Logo „Ladefalke / resch.cloud“ bleibt jetzt unverändert; die
  Bezeichnung aus `INSTALLATION_NAME` steht getrennt daneben (Kopfleiste bzw. Seitenleiste, Anmeldeseite,
  PDF-Kopfzeile, Flottenbilanz vor dem Zeitraum). Angezeigt werden höchstens 30 Zeichen, längere enden mit „…“ –
  Tooltip, Mail-Betreff und Dateinamen behalten den vollen Namen.
- **Grobe Rundung der gesparten Tankkosten:** Beträge, die mit 1 beginnen, werden auf zwei Stellen gerundet
  (18.900 → 19.000 statt 20.000, 1.234 → 1.200); sonst wie bisher (3.580 → 3.500, 349.246 → 350.000).

### Behoben

- Auf dem Handy brach der „Menü“-Knopf neben einer Installationsbezeichnung zweizeilig um.

### Beim Update beachten

- nichts.

## v1.25.0 – 07.12.2026

### Neu

- **Installationsbezeichnung.** Mit `INSTALLATION_NAME` in `.env` (z. B. `INSTALLATION_NAME=Muster GmbH`) steht der
  Name unter dem Logo statt „resch.cloud“ – in der App, auf der Anmeldeseite, in den PDF-Reports und in der
  Flottenbilanz –, im Browser-Tab, im Betreff der Mails („Ladefalke (Muster GmbH) – …“), als Absendername (solange
  dort der Standard „Ladefalke“ steht) und in den Dateinamen der Downloads. Ohne Eintrag bleibt alles wie bisher.
- **Diagramme über lange Zeiträume.** Bei mehr als 36 Monaten zeigen die Säulen und die €/kWh-Linien in Dashboard
  und Zusammenfassung Quartale statt Monate, bei noch längeren Zeiträumen Halbjahre bzw. Jahre („Je Quartal“ usw.).

### Geändert

- **Gesparte Tankkosten grob gerundet** – Summe und Ø pro Monat und Auto, auch in der Flottenbilanz (z. B. 3.580 →
  3.500 €, 14.600 → 15.000 €). Es ist eine grobe Schätzung; die Rechnung im Tooltip bleibt genau.
- **„Ø pro Tag“** zeigt bei seltenen Ladungen zwei Nachkommastellen (0,03 statt 0,0).

### Behoben

- **Große Summen auf dem Handy.** 6- bis 8-stellige Zahlen liefen in den Kacheln über den Rand (abgeschnitten, ohne
  „€“). Zahlen, die nicht passen, werden jetzt auf Kachelbreite verkleinert; in der Flottenbilanz bekommen lange
  Werte eine kleinere Schrift.

### Beim Update beachten

- nichts. Wer eine Bezeichnung möchte, trägt `INSTALLATION_NAME` in `.env` ein (`sh setup.sh --update` legt den
  leeren Eintrag an) und startet mit `docker compose up -d` neu.

## v1.24.2 – 04.12.2026

### Behoben

- **„Ø … pro Monat und Auto“ nur noch über vollständige Monate.** Der Schnitt in den Kacheln (Dashboard,
  Auswertungen, Zusammenfassung) und „Ø pro Monat“ auf den Seiten eines Fahrzeugs bzw. einer Fahrer:in und im
  Fahrer:innen-Report verwenden nur noch Monate, die laut Vollständigkeitsprüfung vollständig sind. Monate mit
  fehlenden Rechnungsdaten und der laufende Monat zählen nicht mehr mit – weder bei Kosten, kWh und Ladevorgängen noch
  bei der Zahl der Monate. Bisher machten solche Monate den Schnitt zu klein. Gibt es im Zeitraum keinen
  vollständigen Monat, entfällt die Ø-Angabe.

### Beim Update beachten

- nichts.

## v1.24.1 – 04.12.2026

### Behoben

- **Verständlichere Meldung, wenn der Mailserver nicht erreichbar ist.** Bisher stand dort oft „Network is
  unreachable“, auch wenn nur IPv6 fehlte und der eigentliche Grund bei IPv4 lag (z. B. ein gesperrter Port). Jetzt
  nennt die Meldung diesen Grund: keine Antwort innerhalb von 20 s (Port evtl. durch Firewall, Router oder Provider
  gesperrt), Verbindung abgelehnt oder Servername nicht gefunden. Tipp: Ist Port 587 gesperrt, geht oft Port 465 mit
  „SSL/TLS“.

### Beim Update beachten

- nichts.

## v1.24.0 – 04.12.2026

### Neu

- **Mailversand im Protokoll.** Jede verschickte Mail steht jetzt auf der Seite „Protokoll“ (Objektart „E-Mail“):
  Betreff, Empfänger, Anhänge mit Größe und wer den Versand ausgelöst hat (bei automatischem Versand „System“).
  Fehlgeschlagene Versuche erscheinen hervorgehoben als „Versand fehlgeschlagen“ mit der Fehlermeldung (auch im Syslog
  als Warnung). Gilt für alle Mails: Reports, Fahrer:innen-Reports samt Kopie, Offene Aufgaben, Fristen,
  Server-Warnungen und die Testmail. Der Mailtext wird bewusst nicht gespeichert.

### Beim Update beachten

- nichts.

## v1.23.3 – 03.12.2026

### Geändert

- **Vollständigkeit: nur zugeordnete Karten.** Eine Ladekarte wird nur noch in Monaten erwartet, in denen sie einer
  Person oder einem Fahrzeug zugeordnet war (ein Tag im Monat genügt). Bisher wurden z. B. BMW-Karten als „ohne
  Eintrag“ gemeldet, obwohl sie im Monat niemandem zugewiesen waren; solche Karten zählen jetzt auch bei „x von y
  Karten“ nicht mehr mit. Bei MSP, die nicht je Karte abrechnen, wird ein Eintrag nur erwartet, wenn mindestens eine
  ihrer Karten im Monat zugeordnet war.

### Beim Update beachten

- nichts.

## v1.23.2 – 03.12.2026

### Geändert

- **Pauschale: Rechnung per Drag & Drop.** Die PDF lässt sich in den Block „3. Rechnung (PDF)“ ziehen; das
  Dateifeld ist eine Ablagefläche wie beim Import. Andere Dateiarten werden abgewiesen. Bisher öffnete der Browser
  eine daneben abgelegte Datei, und die Eingaben im Formular gingen verloren.

### Beim Update beachten

- nichts.

## v1.23.1 – 03.12.2026

### Geändert

- **Dashboard: Hervorheben beim Überfahren.** Fährt die Maus über eine Farbe (Legende, Tortenstück, Säulensegment,
  Balken, Linie oder Punkt), wird dieselbe Reihe in allen Diagrammen der Seite hervorgehoben und der Rest
  abgeblendet – eine Person also in „€/kWh je Fahrer:in“ und „Ladekosten je Fahrer:in“ gleichzeitig; MSP und CPO
  jeweils in ihrem Diagramm. Die Linien lassen sich jetzt auch direkt überfahren.
- **€/kWh je Fahrer:in: deutlichere Gesamtlinie.** Dicker als bisher; beim Überfahren wird sie hervorgehoben und
  die Personen nur in diesem Diagramm abgeblendet.

### Beim Update beachten

- nichts.

## v1.23.0 – 02.12.2026

### Geändert

- **Dashboard und Zusammenfassung: €/kWh je Fahrer:in statt kWh je Fahrer:in.** Im Monat waagrechte Balken für die
  fünf Personen mit den meisten kWh und „Weitere“ (Tooltip mit den enthaltenen Personen), dazu eine dicke Linie beim
  Gesamtwert aller Fahrer:innen; bei mehreren Monaten Linien je Monat – dünn für die fünf Personen, dick für den
  Gesamtwert, Legende rechts daneben. Gerechnet wird der Rohwert Ladekosten ÷ kWh (ohne die Gewichtung der
  Topliste). Die Größe bleibt auch bei sehr vielen Fahrer:innen gleich; alle Einzelwerte stehen weiter unter
  „Als Tabelle“.

### Beim Update beachten

- nichts.

## v1.22.0 – 02.12.2026

### Neu

- **Server-Warnung ab 75 %**: Liegt die Last des Servers (Ø der letzten 15 Minuten im Verhältnis zu den CPU-Kernen)
  oder die Belegung des Datenträgers mit `data/` bei 75 % oder mehr, erscheint für Admins ein roter Punkt bei
  „Einstellungen“ (führt zu System → Server, dort ist der Wert rot markiert), und alle aktiven Admins mit
  E-Mail-Adresse bekommen eine Mail – beim Überschreiten und als Entwarnung, sobald der Wert wieder darunter liegt;
  eine weitere Warnung derselben Art höchstens alle 24 Stunden. Nur mit eingerichtetem Mailserver; im
  Versandprotokoll als „Server-Warnung“.

### Geändert

- **Last unter Einstellungen → System** wird jetzt in Prozent angezeigt (15-Minuten-Ø je CPU-Kern), die Ø-Werte über
  1 / 5 / 15 Minuten stehen daneben.

### Beim Update beachten

- nichts (die Datenbank wird beim Start automatisch angepasst, vorher legt die App eine Sicherung an).

## v1.21.0 – 02.12.2026

### Neu

- **Server unter Einstellungen → System**: Last des Hosts (Ø 1 / 5 / 15 Minuten, mit Zahl der CPU-Kerne) und
  Speicherplatz des Datenträgers mit dem Ordner `data/` (belegt, frei, gesamt); Warnzeichen bei Überlast bzw. ab
  90 % Belegung. Die Datenbank zählt mit, wenn ihr Docker-Volume auf demselben Datenträger liegt.

### Geändert

- **Update-Hinweis führt direkt zur Release-Seite**: „Update auf … verfügbar ↗“ (Footer bzw. Seitenleiste) öffnet die
  GitHub-Seite des neuen Releases mit Änderungen und Update-Anleitung in einem neuen Tab; unter Einstellungen → System
  steht dafür „Release-Seite ↗“ statt des Links auf das Änderungsprotokoll.

### Beim Update beachten

- nichts.

## v1.20.2 – 02.12.2026

### Behoben

- **Browser-„Zurück“ nach dem Speichern**: Speichert man auf einer Seite (z. B. die E-Mail-Adresse einer Fahrer:in
  nach einem Sprung aus den Aufgaben), führt ein einziges „Zurück“ wieder zur vorigen Seite – bisher brauchte es zwei.
- **„Zurück“ zeigt den aktuellen Stand**: Die vorige Seite wird neu geladen statt aus dem Zwischenspeicher des
  Browsers gezeigt; ein gerade erledigter Punkt steht unter „Aufgaben“ also nicht mehr als offen da (ADR 0026).

### Beim Update beachten

- nichts.

## v1.20.1 – 01.12.2026

### Behoben

- **Salzburg AG, neueres Rechnungslayout (ab 11/2026)** wird wieder gelesen: Die Teilrechnung trägt im Seitenkopf
  „Rechnung …“ statt „Dokument-Nr.“; bisher scheiterte der Import mit „Keine Salzburg-AG-Rechnung gefunden“. Ältere
  Layouts („Dokument-Nr.“, „Belegnummer“) werden weiter erkannt.
- **Salzburg AG**: keine Warnung „Ladeende nicht gefunden“ mehr, wenn ein Ladevorgang in derselben Minute endet, in
  der er beginnt.

### Beim Update beachten

- nichts.

## v1.20.0 – 01.12.2026

### Neu

- **Pauschalen mit Anzahl der Ladevorgänge**: freiwilliges Feld „Ladevorgänge im Monat“, bei bestehenden Pauschalen
  nachtragbar (in der Tabelle führt „–“ direkt zum Formular). Die Anzahl zählt in der Auswertung in die Zeile
  „Pauschalen“ und die Gesamt-Anzahl der Ladevorgänge; ohne Angabe zählt die Pauschale wie bisher als 0.
- **Pauschalen mit PDF-Rechnung**: beim Anlegen oder nachträglich eine PDF anhängen, ersetzen oder entfernen. Sie
  wird wie die anderen Rechnungen abgelegt (auch in der Sicherung), aber nicht ausgelesen; anzeigen im Formular oder
  über „PDF ↗“ in der Pauschalen-Tabelle.
- **Pauschalen-Formular wie die Import-Vorschau**: nummerierte Blöcke, rechts die Miniatur der Rechnung – ein Klick
  klappt die ganze PDF darunter auf.

### Geändert

- **Import-Seite**: „Laderechnungen hochladen“ steht immer oben, vor den offenen Vorschauen. Der Abschnitt
  „Pauschalen“ ist eingeklappt und öffnet sich beim Wechsel des Jahres und nach dem Speichern einer Pauschale.

### Beim Update beachten

- Migrationen 0041 und 0042 (neue Spalten, laufen automatisch). Sonst nichts.

## v1.19.0 – 01.12.2026

### Geändert

- **Vorsteuerabzug je Unternehmen statt je Fahrzeug**: Unter Einstellungen → Kosten und Umsatzsteuer gibt es einen
  einzigen „Vorsteuerabzug“ in Prozent für alle Ladungen und Gebühren, mit und ohne Fahrzeug (bisher „Vorsteuerabzug
  ohne Fahrzeug“). Das Feld auf der Fahrzeugseite entfällt: Die bisher genannte Luxustangente betrifft nur
  Anschaffung und Leasing, nicht den Ladestrom. Was den Abzug auf Ladekosten wirklich mindert (Kleinunternehmer,
  steuerbefreite Umsätze, Vorsteuerschlüssel), gilt für das ganze Unternehmen – in Österreich, Deutschland und der
  Schweiz gleich. Begründung: [ADR 0025](docs/adr/0025-vorsteuer-je-unternehmen.md).

### Beim Update beachten

- Migration 0040 löscht den Vorsteuerabzug je Fahrzeug. Hatten alle Fahrzeuge denselben Wert, wird er übernommen;
  wer unterschiedliche Werte eingetragen hatte, prüft danach den Vorsteuerabzug unter Einstellungen → Kosten und
  Umsatzsteuer.

## v1.18.1 – 30.11.2026

### Behoben

- **„Ø … pro Monat und Auto“** in den Kacheln (Dashboard, Auswertungen, Zusammenfassung) zählt nur noch Monate mit
  Ladungen: je Fahrzeug die Monate, in denen es geladen hat. Bisher wurde durch alle Monate des Zeitraums geteilt,
  sodass fehlende Daten oder später dazugekommene Fahrzeuge den Schnitt zu klein machten. Ebenso „Ø pro Monat“ bei
  einer Person oder einem Fahrzeug. Begründung: [ADR 0024](docs/adr/0024-schnitt-nur-monate-mit-daten.md).

### Beim Update beachten

- nichts.

## v1.18.0 – 30.11.2026

### Geändert

- **Neue Lizenz: EUPL-1.2** (Europäische Lizenz für freie Software) statt AGPL-3.0-or-later – ebenfalls Copyleft,
  in allen EU-Amtssprachen gleich verbindlich und auch für die Nutzung über das Netz. Releases bis v1.17.2 bleiben
  unter der AGPL. Begründung: [ADR 0023](docs/adr/0023-lizenz-eupl.md).
- Lizenztexte der mitgelieferten Fremdbestandteile vollständig: Leaflet.heat, simpleheat und Pico CSS liegen jetzt
  mit ihren Lizenztexten bei; die README listet alle Bestandteile mit Lizenz und Fundort des Lizenztexts.

### Beim Update beachten

- nichts. Wer eine veränderte Version für andere betreibt: Quelltext weiterhin über `QUELLTEXT_URL` angeben, jetzt
  nach EUPL-1.2.

## v1.17.2 – 30.11.2026

### Geändert

- Die Release-Notes auf GitHub enthalten jetzt die Update-Anleitung mit der jeweiligen Version (mit `setup.sh`, von
  Hand, selbst gebaut).
- Abhängigkeiten aktualisiert: pdfplumber 0.11.11, fonttools 4.69.1, PyYAML 6.0.4, charset-normalizer 3.5.3.

### Beim Update beachten

- nichts.

## v1.17.1 – 30.11.2026

### Geändert

- Releases erscheinen ab dieser Version auch auf GitHub unter „Releases“, mit den Notizen aus diesem CHANGELOG und
  dem Namen des Images. Ältere Versionen bleiben nur als Tag.

### Beim Update beachten

- nichts (an der App hat sich nichts geändert).

## v1.17.0 – 30.11.2026

### Neu

- Kachel „Tankkosten gespart“ (Dashboard, Auswertungen, Fahrzeug, Fahrer:in): zeigt zusätzlich die Ø Ersparnis
  pro Monat und Auto – wie bei Kosten und kWh; auf den Seiten eines Fahrzeugs bzw. einer Fahrer:in pro Monat.
  Gemittelt wird wie bei den Kosten über die Fahrzeuge mit Ladungen (ohne Gäste, Pauschalen und nicht zugeordnete
  Ladungen).
- Das „?“ an der Kachel zeigt die grobe Rechnung mit den Zahlen des Zeitraums: Strecke aus den geladenen kWh
  (Verbrauch E-PKW), Liter eines Verbrenners dafür mal Ø Spritpreis (gewichtet, jede Ladung mit dem Preis ihres
  Tages) = Tankkosten, abzüglich der tatsächlichen Kosten = Ersparnis.

### Behoben

- Hilfe-„?“: wurde seit v1.16.0 beim Überfahren, Antippen oder Fokussieren zu einem großen blauen Knopf; bleibt jetzt
  ein kleiner Kreis und wird nur blau umrandet (mit Tastatur zusätzlich ein Fokusrahmen).

### Beim Update beachten

- nichts.

## v1.16.0 – 26.11.2026

### Geändert

- Fehler werden sichtbar: Schlägt eine Aktion fehl (z. B. Eintrag inzwischen gelöscht, Fehler auf dem Server, keine
  Verbindung), erscheint rechts unten eine Fehlermeldung – bisher tat ein Klick dann scheinbar nichts. Auch die
  Meldung beim Ändern der eigenen E-Mail-Adresse ohne Berechtigung (Konto) erscheint jetzt am Feld.
- Kein doppeltes Absenden mehr: Der Knopf ist bis zur Antwort gesperrt (z. B. Report-Mail, Import bestätigen,
  Hochladen).
- Einstellungen: Knöpfe wie „Entfernen“, „Hinzufügen“, „Jetzt laden“ sind bei ungespeicherten Änderungen ausgegraut,
  statt diese ohne Rückfrage zu verwerfen.
- Ladevorgänge: Die per Spaltenkopf gewählte Sortierung bleibt beim Filtern erhalten.
- Eingaben bleiben bei Fehlern stehen: „Ohne Dienstwagen“ (Person), „Ohne Fahrer:in“ (Fahrzeug) und PLZ/Ort
  (Ladevorgang) zeigen den Fehler im Formular, statt es zu leeren.
- Viewer: „Karte zuordnen →“ und „Fahrer:in zuordnen →“ sind wie die übrigen Änderungen ausgegraut.
- Import: Der Abschlusskasten blendet sich nicht mehr selbst aus, solange er Knöpfe zum Zuordnen enthält.
- Zeitleiste des Fahrzeugs: Symbole vor „Fahrer:in“ und „Ladekarten“.
- Schmale Bildschirme: Einstellungen mit Tabellen, lange Ladekarten- und Personennamen in Auswahlfeldern und
  große Beträge in den kleinen Kacheln laufen nicht mehr über den Rand bzw. brechen nicht mehr mitten in der Zahl um.
- Schneller: Aufgaben, Report „Offene Aufgaben“ und Report „Zusammenfassung“ (auch der automatische Versand)
  fragen die Zuordnungen einmal ab statt je Ladevorgang bzw. Tag – bei einem Jahr mit vielen Vorgängen ein
  Vielfaches schneller. Die Liste der unplausiblen AC/DC-Angaben zeigt wie die übrigen höchstens 500 Einträge.
- Schneller auf jeder Seite: Die Zahlen im Menü (offene Aufgaben, Stammdaten) werden bis zur nächsten Änderung
  gemerkt statt bei jedem Aufruf neu gezählt. Ladevorgänge: Kartenausschnitt und Sortierung laden nur noch die
  Liste nach (wenige KB statt bis zu mehreren MB). Programmdateien (Skripte, Stile, Kartendaten) behält der Browser
  dauerhaft, eine neue Version lädt er trotzdem sofort. Neuer Datenbankindex auf den Ladebeginn.
- Dunkelmodus: Rollen bei den Benutzer:innen und grüne bzw. gelbe Hinweistexte gut lesbar; gelbe Kennzeichnungen
  (≈ geschätzt, unplausibel) auch im hellen Modus kontrastreicher.
- Schmale Bildschirme: Mehrfachauswahl-Filter bleiben im Fenster, lange Befehle (Einstellungen → System) brechen um,
  Speicherleiste und Meldungen werden vom (umbrochenen) Footer nicht mehr verdeckt, die Quellenangabe der Karte
  überdeckt die Farblegende nicht mehr.
- Aufgeräumt: ungenutzter Code und doppelte CSS-Regeln entfernt; Reste des früher wählbaren Stichtags (Ladeende)
  entfernt – es gilt überall fest der Ladebeginn, am Verhalten ändert sich nichts.
- Einheitlichere Optik: Status-Farben (grün, gelb, rot), Schriftgrößen und Knopfgrößen kommen aus wenigen zentralen
  Werten; im Dunkelmodus passen sich alle grünen und gelben Texte und Rahmen an.
- Gleiche Bausteine überall: Zurück-Knöpfe, Löschen/Entfernen unter dem Formular, Speichern-Knöpfe in Unterformularen,
  Fehler- und Hinweistexte an Feldern, Symbol im Seitentitel (auch Auswertung von Fahrzeug und Fahrer:in, Ladevorgang,
  Benutzer:innen, Zuordnungsformulare), kleine Kacheln beim Import, leere Zustände. „← Alle MSP“ führt wie bei den
  übrigen Stammdaten zur zuletzt angesehenen Liste.
- Texte und Bedienung: Knöpfe einheitlich beschriftet (groß am Anfang, „Speichern“/„Hinzufügen“, „Originaldatei ↗“),
  „1 Ladevorgang“ statt „1 Ladevorgänge“, Deaktivieren meldet sich als Info statt Warnung. Rückfragen vor dem Entfernen
  in den Einstellungen, vor „Manuell zuweisen“ (mit Anzahl) und vor PLZ/Ort am Ladeort. Gesperrte Aktionen nennen den
  Grund einheitlich („Nur für Admins – du bist als Operator angemeldet.“); Einstellungen und MSP zeigen sie Nicht-Admins
  ausgegraut statt gar nicht. Das „?“ öffnet die Erklärung auch per Tippen und Tastatur. „Filter zurücksetzen“ nur bei
  gesetztem Filter; Auswahlkästchen und neue Karten in der Import-Vorschau für Screenreader benannt.

### Behoben

- Benutzer:innen: „Letzte Anmeldung“ wurde in UTC statt in Ortszeit angezeigt.

### Beim Update beachten

- nichts (Migration 0039 – Index auf den Ladebeginn – läuft beim Start automatisch, vorher wird gesichert).

## v1.15.0 – 26.11.2026

### Neu

- Karten-Zuordnung (neu und bearbeiten): Unter den Leasing-Knöpfen setzen „„Gültig ab“ = erste Ladung“ und
  „„Gültig bis“ = letzte Ladung“ den Tag des ersten bzw. letzten Ladevorgangs der Karte (Datum steht im Knopf).
- Fertiges Image auch für ARM-64 (arm64, z. B. Raspberry Pi 4/5 mit 64-Bit-System, ARM-Server). Docker lädt
  automatisch das passende Image; Selbstbauen ist auf solchen Rechnern nicht mehr nötig.
- Entscheidungen mit Begründung als Architecture Decision Records unter `docs/adr/` (nur Dokumentation).

### Beim Update beachten

- nichts

## v1.14.0 – 25.11.2026

### Neu

- Import-Vorschau: Stehen die Uhrzeiten in der Rechnung in UTC (DCS / BMW Charging mit Spalte
  „Datum/Uhrzeit (UTC)“, Salzburg-AG-CSV), weist eine Info unter „2. Prüfen“ auf die Umrechnung in Wiener
  Ortszeit hin (Sommerzeit +2 h, Winterzeit +1 h). Die Spaltenköpfe „Start“ und „Ende“ erklären die Zeitzone
  im Tooltip.

### Beim Update beachten

- nichts

## v1.13.1 – 25.11.2026

### Behoben

- DCS / BMW Charging: Bei langen Ladevorgängen (z. B. „11:07 hh:mm“) steht die Ladedauer in der Rechnung eine
  Zeile tiefer. Sie wurde nicht erkannt (Ende = Start, Warnung „Ladedauer nicht gefunden“), und der Ort enthielt
  zusätzlich „(kWh)“ und einen Betrag. Bereits importierte Vorgänge bleiben unverändert – bei Bedarf die
  Rechnung neu importieren oder das Ende von Hand korrigieren.

### Beim Update beachten

- nichts

## v1.13.0 – 25.11.2026

### Neu

- Import-Vorschau: Über „Import bestätigen und speichern“ erscheint ein grüner Haken „Daten vollständig“, wenn die
  Rechnung neue Ladevorgänge enthält, keine Auffälligkeiten gemeldet werden, alle Vorgänge zugeordnet sind
  (Fahrzeug oder Gastkarte) und AC/DC überall aus der Rechnung oder der CPO-Liste stammt – dann lässt sich die
  Datei guten Gewissens übernehmen.

### Beim Update beachten

- nichts

## v1.12.2 – 25.11.2026

### Behoben

- `setup.sh` erneuert sich beim Update selbst aus dem neuen Release. Bisher blieb im Installationsordner die
  Fassung vom Einrichten liegen – ohne spätere Verbesserungen wie das Aufräumen von `ADMIN_PASSWORD` in `.env`
  oder die Image-Prüfung aus v1.12.1.
- Einstellungen → System: Der Hinweis zu `ADMIN_PASSWORD` in `.env` versprach, `sh setup.sh` räume das beim
  nächsten Update selbst auf – mit älteren Fassungen des Skripts stimmte das nicht. Er nennt jetzt beide Wege.

### Beim Update beachten

- Einmalig das aktuelle Skript holen, damit schon dieses Update es nutzt – im Installationsordner:
  `curl -fsSL https://raw.githubusercontent.com/reschcloud/ladefalke/main/setup.sh -o setup.sh`, dann
  `sh setup.sh`. Ab dann erneuert es sich selbst.

## v1.12.1 – 25.11.2026

### Behoben

- Update-Hinweis erst, wenn das neue Release wirklich installierbar ist: App und `setup.sh` zählen ein Release erst,
  wenn sein Image veröffentlicht ist. Bisher konnte der Hinweis direkt nach dem Taggen erscheinen, während Tests und
  Build noch liefen – ein Update scheiterte dann am fehlenden Image.

### Beim Update beachten

- nichts.

## v1.12.0 – 25.11.2026

### Neu

- **Rechnungen zurückstellen:** Lässt sich eine Datei nicht importieren, kann sie in der Vorschau mit optionaler
  Notiz (z. B. „als Pauschale eintragen“) zurückgestellt werden. Es wird nichts übernommen, weiter geht es mit der
  nächsten Datei. Die Import-Seite listet zurückgestellte Dateien im Kasten „Zurückgestellt“ – mit Link aufs
  Original, „Wieder prüfen“, „Erledigt“ (löscht die Datei) und „Neue Pauschale“. Erneut hochgeladen gilt die Datei
  als bekannt.

### Geändert

- Import-Vorschau: Wurde die Rechnung automatisch erkannt, steht unter „1. Format und Ladeart“ nur noch eine Zeile
  (MSP, Ladeart, Strompreis); die Felder öffnet „Ändern“.

### Beim Update beachten

- nichts (Migration 0038 läuft beim Start; vorher legt die App eine Sicherung an).

## v1.11.0 – 25.11.2026

### Neu

- **AC/DC automatisch:** Nennt die Rechnung keine Stromart, wird sie beim Import zuerst aus einer pflegbaren
  **CPO-Liste** bestimmt (Einstellungen → Datenqualität; z. B. Ionity = immer DC; Kennungen mit Land wie `AT*ION`
  oder ohne Land wie `ION` für alle Länder), sonst aus der **Ø-Leistung** (Grenzen unter Plausibilität). Erst danach
  gilt die Vorgabe des MSP. Bestehende Ladevorgänge ohne Angabe oder mit MSP-Vorgabe lassen sich mit „AC/DC jetzt neu
  bestimmen“ nachziehen; geänderte Leistungsgrenzen tun das automatisch. Angaben der Rechnung und manuelle bleiben.
- Import-Vorschau: Stromart je Ladevorgang mit Herkunft (Rechnung, CPO-Liste, Ø-Leistung, Vorgabe) sichtbar und
  änderbar.
- Import-Vorschau: Miniatur der PDF-Rechnung, per Klick die ganze Rechnung aufklappbar.
- Import: nach dem Hochladen steht, welche Dateien schon bekannt waren; „Alle verwerfen“ für offene Vorschauen.

### Geändert

- Import-Vorschau auf breiten Bildschirmen zweispaltig: links Format (kompakt), Prüfen und Ladekarten, rechts die
  große Rechnungs-Miniatur und darunter „Übernehmen“. Ladevorgänge und Gebühren sind aufgeklappt.
- Parser Elli: neueres Rechnungsformat mit Uhrzeit und „Jänner“.

### Behoben

- Hochladen von Hunderten Dateien auf einmal: Hinweise und die Liste der bekannten Dateien gingen verloren
  (Sitzungs-Cookie zu groß).
- Datumsfeld (Safari): Kalender am Feld ausgerichtet, Trennzeichen robuster.

### Beim Update beachten

- nichts (Migration 0037 läuft beim Start; vorher legt die App eine Sicherung an).

## v1.10.0 – 24.11.2026

### Neu

- **Ohne Dienstwagen:** Hat eine Person in einem Zeitraum bewusst keinen Dienstwagen, aber mit ihrer persönlichen
  Karte geladen, lässt sich das auf ihrer Seite eintragen (Zeitraum, optional Grund) – oder direkt unter „Aufgaben →
  Ladevorgänge ohne Fahrzeug“ mit dem Knopf „ohne Dienstwagen“. Die Ladungen sind dann keine Aufgabe mehr, zählen
  weiter bei der Person und stehen in den Auswertungen als eigener Posten „Ohne Dienstwagen“.
- **Ersatz-/Mietfahrzeug:** Häkchen am Fahrzeug für Autos, die jemand nur vorübergehend fährt. Sie werden normal
  zugeordnet und ausgewertet, lösen aber keine Prüfungen der Dienstwagen aus (Lücken ohne Fahrer:in, Ladekarten je
  Fahrzeug, Vignette, Streckenmaut, Leasing).

### Geändert

- Seitentitel bleiben beim Scrollen oben stehen (bei schmalem Fenster unter der Menüleiste); der Inhalt scrollt
  darunter durch. Sprungziele innerhalb einer Seite landen unter dem Titel statt dahinter.

### Beim Update beachten

- nichts (Migration 0036 läuft beim Start; vorher legt die App eine Sicherung an).

## v1.9.0 – 24.11.2026

### Geändert

- Ladevorgänge-Liste und Export schneller: die Person je Vorgang wird aus einmal geladenen Zuordnungen bestimmt
  statt je Vorgang abgefragt (Zeitraum „Jahr“: 54 statt 2.391 Datenbankabfragen, rund sechsmal so schnell). Die
  Liste selbst wird nicht gecacht – sie merkt sich die Filter für „← Alle …“ und das Blättern.
- Kein Admin-Passwort mehr in `.env`: `setup.sh` legt den ersten Admin nach dem Start per Befehl an und zeigt das
  Passwort einmal an. Ohne Konto zeigt die App „Ersten Admin anlegen“ im Browser. Notfall-Zugang (kein Admin mehr,
  Passwort vergessen): `docker compose exec app python -m werkzeuge.admin [benutzername]`. `ADMIN_USER` und
  `ADMIN_PASSWORD` sind nur noch optional; stehen sie noch in `.env`, weist Einstellungen → System darauf hin.

### Beim Update beachten

- `sh setup.sh` entfernt `ADMIN_USER`/`ADMIN_PASSWORD` aus `.env`, sobald es Konten gibt, und startet die App einmal
  neu. Am Konto ändert sich nichts – es gilt das Passwort, das zuletzt in der App gesetzt wurde. Von Hand: die beiden
  Zeilen löschen und `docker compose up -d`.

## v1.8.0 – 24.11.2026

### Geändert

- Schneller: Die Monatsdiagramme (Dashboard, Zusammenfassung) entstehen im selben Durchlauf wie die Auswertung des
  Zeitraums statt aus einer eigenen Auswertung je Monat (Dashboard „Jahr“ bei gleichen Werten etwa dreimal so
  schnell).
- Seiten-Cache für Dashboard, Auswertungen (Übersicht, Fahrzeug, Fahrer:in, CPO) und Reports: eine berechnete Seite
  wird je Benutzer:in und Adresse gemerkt und sofort wieder ausgeliefert, bis sich Daten ändern (jede gespeicherte
  Änderung macht alle gemerkten Seiten ungültig; höchstens 10 Minuten, nur am selben Tag). Seiten mit Meldungen
  kommen nie aus dem Cache. Von Hand neu rechnen: harter Reload im Browser (Strg+Shift+R bzw. Cmd+Shift+R).

### Beim Update beachten

- nichts. Daten, die von außerhalb der App geändert werden (z. B. Wiederherstellen einer Sicherung per Kommando),
  erscheinen auf gemerkten Seiten spätestens nach 10 Minuten bzw. nach einem Neustart der App.

## v1.7.3 – 24.11.2026

### Behoben

- Dashboard und Auswertungen auf langsamen Servern sehr träge (Zeitraum „Jahr“ bzw. „Alles“, z. B. 15 s auf einem
  Mac mini): je Ladevorgang wurde einzeln nachgefragt, wem die Karte am Tag gehörte und wer das Fahrzeug fuhr –
  bei einem Jahr über 10.000 Datenbankabfragen. Die Zuordnungen werden jetzt je Auswertung einmal geladen
  (Jahr: 762 statt 10.087 Abfragen, rund 2,5× schneller; auf langsamen Servern mehr, weil dort jede Abfrage teurer
  ist).

### Beim Update beachten

- nichts.

## v1.7.2 – 24.11.2026

### Behoben

- `setup.sh`, neue Installation nach einem abgebrochenen Versuch: Lag die Datenbank des ersten Versuchs noch da (Volume
  `ladefalke_pgdata`), aber keine `.env`, entstand ein neues Passwort, mit dem die App nicht in die alte Datenbank kam
  – sie startete immer wieder neu. Jetzt fragt das Skript, ob die alte Datenbank gelöscht werden soll (nie
  automatisch, auch nicht mit `--ja`).
- Startet die App nicht, wartet `setup.sh` nicht mehr 10 Minuten, sondern bricht ab, sobald der Container neu
  startet, und zeigt die Fehlerzeilen – beim falschen Datenbank-Passwort mit Anleitung.
- Servername für das Zertifikat: `setup.sh` prüft die Eingabe (IP-Adresse oder Rechnername) und lässt sie bestätigen;
  die App überspringt ungültige Angaben in `TLS_NAMEN` mit Warnung, statt beim Start abzustürzen.

### Beim Update beachten

- nichts.

## v1.7.1 – 24.11.2026

### Geändert

- `setup.sh` prüft, ob sudo nötig ist: Docker installieren oder den gestoppten Docker-Dienst starten, Zugriff auf
  Docker ohne Gruppe `docker` (dann Compose über sudo). Es sagt vorher, wofür, und fragt das Passwort einmal ab;
  ohne Terminal eine klare Meldung statt einer hängenden Abfrage. Gehört eine bestehende Installation root (früher
  mit sudo eingerichtet), bietet es an, sich mit sudo neu zu starten. Die Ausgabe nennt die Rechte („ohne sudo“,
  „Docker über sudo“, „als root“).

### Beim Update beachten

- nichts.

## v1.7.0 – 24.11.2026

### Neu

- Geodaten lädt die App selbst: die GeoNames-Postleitzahlen für die Verortung der Ladeorte beim ersten Start, nach
  jedem Update und monatlich (download.geonames.org, es werden keine Daten gesendet); danach werden alle Ladeorte neu
  verortet. Ohne Internet gilt `data/geo/allCountries.zip` bzw. `.txt`. Das Einspielen per Befehl entfällt.
- Hinweis auf neue Versionen: die App sieht täglich auf GitHub nach und zeigt neben der Version „Update auf …
  verfügbar“.
- Einstellungen → System: installierte Version, Update-Anleitung, Stand der Geodaten mit „Jetzt aktualisieren“;
  beides abschaltbar.
- Installation mit einem Befehl: `curl -fsSL https://raw.githubusercontent.com/reschcloud/ladefalke/main/setup.sh | sh`
  – installiert bei Bedarf Docker (nach Rückfrage, get.docker.com), legt den Ordner `ladefalke` an, legt sich selbst
  dort ab und wartet, bis die App bereit ist.
- Update: `sh setup.sh` im Installationsordner bietet ein neueres Release an (`--update` geht weiter).

### Beim Update beachten

- nichts. Wer die Postleitzahlen bisher von Hand eingespielt hat: `data/geo` kann bleiben (dient nur noch als
  Rückfall ohne Internet). Nach dem Update lädt die App die Geodaten einmal neu.

## v1.6.1 – 23.11.2026

### Neu

- `setup.sh`: Installation in einem Schritt – ermittelt das neueste Release, holt dessen `compose.yaml` und
  `.env.example`, erzeugt alle Passwörter und Schlüssel zufällig (Datenbank, erster Admin, `SECRET_KEY`,
  `BACKUP_PASSWORT`), fragt den Servernamen für das Zertifikat, legt die Datenordner an und startet. Eine vorhandene
  `.env` bleibt unverändert.
- Update mit `sh setup.sh --update [x.y.z]`: zeigt die Hinweise „Beim Update beachten“ der übersprungenen Versionen,
  sichert und ersetzt `compose.yaml`, ergänzt neue Einträge in `.env`, setzt die Version und startet neu.
- README: Rechnungsformate vollständig (EnBW und Salzburg AG auch als CSV, Shell Recharge); USt.-Hinweis aktuell.

### Geändert

- README: Installation mit Voraussetzungen ganz oben; Entwicklung eigener Abschnitt.
- `.env.example`: Datenbank und Benutzer heißen `ladefalke` (vorher `ladekosten`); bestehende Installationen behalten
  ihre `.env`.

### Beim Update beachten

- nichts (bestehende `.env` nicht ändern – insbesondere `POSTGRES_DB`/`POSTGRES_USER` nicht umbenennen).

## v1.6.0 – 23.11.2026

### Neu

- Benachrichtigung bei Fristen (Mein Konto → „Bei Fristen benachrichtigen“): Mail, sobald eine Frist (Leasing-Ende,
  Führerscheinkontrolle, Vignette, Streckenmaut FLEX) in die Hinweisfrist fällt und noch einmal, wenn sie abläuft –
  mit den betroffenen Fahrzeugen bzw. Personen im Text und dem Report „Offene Aufgaben“ im Anhang. Geprüft einmal
  täglich ab 7 Uhr; je Frist und Stufe eine Mail, ein neues Datum beginnt von vorn. Im Versandprotokoll unter
  „Reports“.
- Spritpreise aus dem EU Weekly Oil Bulletin (Europäische Kommission): Monatsmittel für das Land des Unternehmens
  und den gewählten Kraftstoff (Diesel oder Euro-Super 95) als Spritpreise ab dem 1. des Monats. Automatisch einmal
  pro Woche (abschaltbar; nur ein Download von energy.ec.europa.eu, es werden keine Daten gesendet), auf Knopfdruck oder per
  Hochladen der Datei (Einstellungen → Auswertungen → Gesparte Tankkosten).

### Geändert

- Einstellungen übersichtlicher: Rubriken grob nach dem Menü, einklappbar (Zustand bleibt im Browser), Suche oben
  (blendet Rubriken ohne Treffer aus, markiert passende Felder). Fristen nach Relevanz: überregional zuerst,
  Österreich-Funktionen (Vignette, Streckenmaut FLEX) darunter.
- Stichtag eines Ladevorgangs fest auf Ladebeginn; die Auswahl entfällt.
- Mein Konto: Abos geordnet – Benachrichtigung, Reports nach Zeitplan, Monatsreports.
- Einheitliche Kästen (wie beim Versand in den Einstellungen) für zusammengehörige Optionen: Mein Konto (Theme,
  Zeitraum, Abos), Einstellungen (Plausibilität, kWh-Schätzung, Vorsteuer, Steuersätze, Kennzeichnung,
  Aufbewahrung, Syslog), MSP-Seite (Parser, Vorgaben für Importe). Lange Steuersatz-Liste mit eigenem Bildlauf.
- „Strompreis private Ladungen“ aus den Einstellungen entfernt: Der Preis für Importe ohne Kostenangabe (has.to.be)
  liegt jetzt beim MSP (Stammdaten → MSP), belegt die Import-Vorschau vor und merkt sich den zuletzt verwendeten.
- Ladevorgänge: Ohne Filter geöffnet (z. B. über das Menü) gilt der vorausgewählte Zeitraum aus „Mein Konto“
  statt „Alles“; Links mit Filtern (z. B. von Detailseiten) zeigen ohne Zeitraum weiterhin alles.
- Listen der Stammdaten (MSP, Ladekarten, Fahrzeuge, Fahrer:innen) mit Symbol und Farbe der Art im Titel.

### Behoben

- Aufgaben „Ladevorgänge ohne Fahrzeug“: Je Karte steht die Ursache. Gehört die Karte einer Person, die damals kein
  Fahrzeug hatte, führt „Fahrzeug zuordnen“ zur Person (Zeitraum vorbelegt, danach zurück) statt des irreführenden
  „Karte zuordnen“; das bleibt für Tage, an denen die Karte keine Zuordnung hat. Auch im Report „Offene Aufgaben“.

### Beim Update beachten

- Stichtag: War „Ladeende“ eingestellt, ordnet die App beim ersten Start alle automatisch zugeordneten Ladevorgänge
  nach Ladebeginn neu zu (manuelle bleiben). Monatssummen können danach leicht von den Rechnungen abweichen
  (Ladungen über Monatsgrenzen).
- Migration 0034: Der bisherige „Strompreis private Ladungen“ wird zum Strompreis des has.to.be-MSP (bzw. der zuletzt
  beim Import verwendete Preis).

## v1.5.0 – 23.11.2026

### Geändert

- Meldungen nach Aktionen (z. B. „gespeichert“) als Karten rechts unten über der Seite statt als Banner oben –
  die Seite verschiebt sich nicht mehr. Hinweise blenden sich nach 8 s aus (Maus darüber hält an), Warnungen und
  Fehler bleiben bis „×“.
- Nach dem Speichern (oder einem anderen Formular) bleibt die Seite an ihrer Stelle, statt nach oben zu springen,
  wenn man auf derselben Seite landet.
- Kacheln überall gleich groß (Dashboard, Auswertungen, Detailseiten, PDF-Reports – auch über die Reihen); in allen
  Reports wie in der Flottenbilanz deutlich vom Hintergrund abgesetzt (Fläche und feiner Rahmen).
- Symbol der Ladevorgänge (Ladestation) in den Kacheln pink wie die Heatmap.
- Abhängigkeiten aktualisiert: FastAPI 0.165, Pydantic 2.14.4.

### Beim Update beachten

- nichts

## v1.4.0 – 23.11.2026

### Neu

- Tatsächliche Kosten: Dashboard, Auswertungen, Listen und Reports zeigen netto plus den Teil der USt., der nicht als
  Vorsteuer zurückkommt („Kosten“ statt „Kosten netto“). Vorsteuerabzug je Fahrzeug in Prozent (voll, keiner,
  anteilig z. B. wegen Luxustangente), Standard für Posten ohne Fahrzeug und Land des Unternehmens in den
  Einstellungen; ausländische USt. zählt immer voll. Nennt eine Rechnung keine USt., wird sie mit der neuen
  Steuersatz-Tabelle (Land, gültig ab, Satz – vorbelegt, änderbar) geschätzt und mit ≈ gekennzeichnet. Ladevorgang:
  Kosten mit Netto und USt.; Export mit Netto, USt., Satz und Land.
- Hinweis bei den Kosten (Dashboard, Auswertungen, Zusammenfassung, Fahrer:innen-Report), dass Summen Näherungen sind.
- Import übernimmt die USt. der Rechnung je Posten – auch die bisher ignorierte ausländische (DCS, EnBW, Elli) und
  Reverse Charge (DCS, zählt wie inländische USt.). Bereits importierte Rechnungen werden nach dem Update einmal im
  Hintergrund erneut gelesen und ergänzt; erneut auslösbar unter Einstellungen → Steuersätze.

### Geändert

- Einstellungen → Auswertungen: „Vergleich mit Verbrennern“ (Verbrauch E-PKW und Verbrenner) und zwei Unterabschnitte
  mit Schalter – „CO₂e-Einsparung“ und „Gesparte Tankkosten“ (wie die Führerscheinkontrolle). Spritpreise als Liste
  mit „gültig ab“; jede Ladung nimmt den Preis ihres Tages, Pauschalen den ihres Monats.
- Flottenbilanz: alle Kacheln gleich groß, Zahlen etwas kleiner. CO₂e ab 1.000 kg in ganzen Tonnen (auch in
  Dashboard und Auswertungen).
- Spritpreis und Strompreis privater Ladungen ohne „netto“: einzutragen ist, was tatsächlich gezahlt wird.
- Kennzahlen-Kacheln (Dashboard, Auswertungen, CPO, Detailseiten, PDF-Reports, Flottenbilanz) mit Symbol vor der Zahl:
  Ladestation bei den Ladevorgängen, Geld bei Ø €/kWh und gesparten Tankkosten, Stoppuhr bei der Ladedauer, grünes
  Blatt bei CO₂e (übrige Symbole blau).
- Flottenbilanz: Kacheln deutlicher vom weißen Hintergrund abgesetzt (dunklere Fläche, feiner Rahmen).

### Beim Update beachten

- Migration 0031 (vorher wird gesichert); danach berechnet die App die tatsächlichen Kosten einmal neu. Alle
  Fahrzeuge starten mit 100 % Vorsteuerabzug – Fahrzeuge ohne oder mit anteiligem Abzug auf der Fahrzeugseite
  anpassen; Steuersätze unter Einstellungen → Kosten und USt. prüfen. Der USt.-Nachtrag aus den Originalrechnungen
  läuft nach dem Start im Hintergrund (je nach Menge einige Minuten); bis dahin ist die USt. geschätzt (≈).
- Migration 0032: Ein bisher eingetragener Spritpreis wird zum ersten Eintrag der Liste (gültig ab 1.1.2020), die
  Schalter für CO₂e-Einsparung und Tankkosten sind an, wenn die Werte bisher eingetragen waren.

## v1.3.0 – 21.11.2026

### Neu

- CO₂e-Einsparung gegenüber Verbrennern (grobe Schätzung): in den Einstellungen (Auswertungen) CO₂e des Stroms
  (g/kWh, leer = aus), Verbrauch E-PKW (20 kWh/100 km), Verbrauch Verbrenner (7,4 l/100 km) und Emissionen Verbrenner
  (3,2 kg/l). Eingeschaltet zeigen Dashboard und Auswertungen eine Kachel „CO₂e eingespart“; in der Flottenbilanz
  ersetzt sie die Zahl der Fahrer:innen.
- Eingesparte Tankkosten gegenüber Verbrennern (grobe Schätzung): Spritpreis netto (€/l) in den Einstellungen,
  leer = aus; Verbrauchswerte wie bei CO₂e. Tankkosten eines Verbrenners für dieselbe Strecke minus die tatsächlichen
  Kosten netto, als Kachel „Tankkosten gespart“ in Dashboard und Auswertungen; in der Flottenbilanz statt „Ø kWh je
  Fahrzeug“.
- Vorausgewählter Zeitraum je Benutzer:in (Mein Konto → Darstellung): Monat, Quartal, Halbjahr, Jahr oder Alles –
  gilt für Dashboard, Auswertungen und Reports, wenn kein Zeitraum gewählt ist; jeweils der Zeitraum, der den
  Vormonat enthält. Standard bleibt der Vormonat (Migration 0030).
- Neue Symbole (Material Design Icons, wie in Home Assistant): im Untermenü „Stammdaten“, farbig je Art – Fahrzeug
  blau, Person violett, Ladekarte türkis, MSP orange; Warnung, Erledigt, Frist, E-Mail, Schloss usw. als Symbol statt
  Zeichen, auch in den PDF-Reports.
- Detailseiten von Fahrzeug, Fahrer:in, Ladekarte und MSP tragen das Symbol ihrer Art im Titel; ihre Abschnitte
  (Fahrzeug, Fahrer:innen, Ladekarten, Zuordnungen, Letzte Ladevorgänge) haben Symbol und Linie in der passenden Farbe.

### Geändert

- Kennzahlen-Kacheln in Dashboard und Auswertungen gleichmäßig auf zwei Reihen (bei 7–8 Kacheln vier Spalten,
  schmal zwei), damit Zahlen und Beschriftungen nicht umbrechen.
- Summen in Kacheln (Dashboard, Auswertungen, CPO, Detailseiten, PDF-Reports, Flottenbilanz) ohne Nachkommastellen:
  Kosten, Einsparungen und CO₂e (immer in kg) ganzzahlig; Durchschnitte wie Ø €/kWh unverändert. Einzelne
  Ladevorgänge und Importe zeigen weiter Cent-genau.
- Zeitangaben in Tagen (Fristen, letzter Ladevorgang, Lücken) bei längeren Zeiträumen gröber: ab 30 Tagen in ganzen
  Monaten, ab einem Jahr nur „1 Jahr“ bzw. „über 1 Jahr“.
- „Zuordnungen“ und „Zeitleiste“ sind eine Seite mit den Ansichten Zeitleiste (Standard) und Liste; im Menü
  „Stammdaten“ nur noch ein Eintrag „Zuordnungen“.
- Das Fahrzeug-Symbol ist ein einfaches Auto (statt E-Auto); Fristen unter „Aufgaben“ und im Report zeigen Auto bzw.
  Person.
- Aufgaben und Report „Offene Aufgaben“: Fristen je Art in eigenen Abschnitten (Leasing-Ende,
  Führerscheinkontrolle, Vignette, Streckenmaut FLEX), unter „Aufgaben“ mit eigener Kachel je Art.
- Meldungen stehen immer unter den Kacheln: unter „Aufgaben“ die Fristen, „Ladekarten je Fahrzeug“ und Lücken; auf den
  Seiten von Fahrzeug, Fahrer:in und Ladekarte „Offen: …“.
- Menü: Am Punkt „Aufgaben“ steht statt des roten Punkts die Zahl der offenen Punkte (Tooltip: Aufschlüsselung).
- Report „Zuordnungen am Stichtag“ dichter: je Karte höchstens zwei Zeilen (Name · „über …“, darunter Kennung und
  Vertrag), kleinere Abstände – etwa doppelt so viele Personen je Seite.
- Zuordnungen haben je eine zuständige Seite, auf der Überschneidungen sichtbar sind: Ladekarten werden nur bei der
  Karte zugeordnet, Fahrzeuge nur bei der Person (dort jetzt auch „Fahrerwechsel“). Auf der Fahrzeugseite öffnet
  „Fahrer:in zuordnen →“ die Person mit vorbelegtem Fahrzeug und kehrt danach zurück; „Ohne Fahrer:in“ hat dort ein
  eigenes Formular. Die übrigen Seiten zeigen „bei Person ändern →“ bzw. „bei Karte ändern →“, und die
  Bearbeitungsseite einer Zuordnung zeigt die übrigen Zeiträume derselben Person bzw. Karte.

### Behoben

- Report „Karten und Preise je CPO“: Die Überschrift „CPO mit Sparpotenzial“ und die Kopfzeile eines großen CPO
  standen jeweils allein auf einer Seite, und die Tabelle „MSP je Stromart“ erschien erst am Ende des Blocks. Lange
  CPO-Blöcke stehen jetzt untereinander und laufen über Seiten (Tabellenkopf wiederholt); die Überschrift bleibt beim
  ersten CPO.

### Beim Update beachten

- nichts (Migration 0030 läuft beim Start automatisch, vorher wird gesichert). Die Schätzungen „CO₂e eingespart“
  und „Tankkosten gespart“ sind aus, bis unter Einstellungen → Auswertungen CO₂e des Stroms bzw. ein Spritpreis
  eingetragen ist.

## v1.2.0 – 20.11.2026

### Neu

- Ladekarten je Fahrzeug: Zuordnungen „Karte → Fahrzeug“ nur innerhalb des Leasings (ein offenes Ende wird auf das
  Leasing-Ende begrenzt); bestehende Zuordnungen außerhalb werden zur Aufgabe. Zeiträume, in denen einem Fahrzeug
  weniger oder mehr Karten direkt zugeordnet sind als erlaubt (Einstellungen: an/aus, Mindest- und Höchstzahl, Standard
  genau 1), erscheinen beim Fahrzeug, unter „Aufgaben“ und im Report „Offene Aufgaben“.
- Fahrzeugseite: gemeinsame Zeitleiste mit Fahrer:innen und darunter den Ladekarten, Befunde der Kartenprüfung
  markiert.
- Warnung beim Fahrzeug, wenn Fahrer:innen, Vignette oder Streckenmaut FLEX außerhalb des Leasings liegen
  (offene Fahrer:in-Zuordnung erst nach dem Leasing-Ende; Vignette/Streckenmaut nur komplett außerhalb).
- Ladekarten: Die Liste zeigt bei Fahrzeugkarten neben dem Kennzeichen, wer das Fahrzeug heute fährt, und den letzten
  Ladevorgang je Karte (mit „vor x Tagen“); die Detailseite Kennzahlen (wie bei Fahrzeug und
  Fahrer:in) sowie ersten und letzten Ladevorgang mit Link.

### Behoben

- Fahrer:in: Der Knopf „Heute“ neben „Letzte Führerscheinkontrolle“ sitzt bündig neben dem Datumsfeld.
- Monatssäulen (Dashboard, Reports) über lange Zeiträume: Die Achse zeigt nur noch Quartale bzw. Jahre statt jedes
  Monats (die Texte überlagerten sich); der Tooltip trifft auch bei schmalen Säulen den richtigen Monat.
- README „Betrieb“ durchgehend auf das fertige Image ausgerichtet: Wiederherstellen, Update mit geänderter
  `compose.yaml`, PostgreSQL-Hauptversion nur gemeinsam mit einem Ladefalke-Release (das `pg_dump` im Image muss zur
  Datenbank passen).

### Beim Update beachten

- Die Prüfung der Kartenanzahl ist eingeschaltet (genau 1 Karte je Fahrzeug). Fahrzeuge ohne bzw. mit mehreren
  Fahrzeugkarten erscheinen danach unter „Aufgaben“ – Grenzen oder Abschalten unter Einstellungen → Fristen.

## v1.1.0 – 19.11.2026

### Neu

- Abhängigkeiten werden auf GitHub geprüft: Dependabot schlägt Updates vor (Python-Pakete, Basis-Image, PostgreSQL,
  Actions), der Workflow „Prüfung“ testet jeden Push und Pull Request und sucht wöchentlich mit `pip-audit` nach
  bekannten Sicherheitslücken.
- Lock-Dateien heißen `requirements-lock.txt` und `requirements-dev-lock.txt` (Dependabot erkennt nur `.txt`).
- Ältere Rechnungsformate werden erkannt: Salzburg AG (Layout bis etwa 2024 mit „Belegnummer“) und Elli bzw.
  „Easy Charging“ (Rechnung bis etwa 2023, mit Uhrzeit, EVSE-ID, AC/DC und eindeutiger ID je Ladevorgang;
  „Grundgebühr“ als Gebühr der Karte, auch Rechnungen nur mit Grundgebühr).
- Wien Energie: ältere Rechnungen (bis etwa 2023) mit der Vertragsnummer statt einer Kartennummer nach „Ladekarte:“.

### Geändert

- Lücken ohne Fahrer:in: Mit Leasing-Ende wird der ganze Leasingzeitraum geprüft, auch künftige Zeiträume (z. B. eine
  Zuordnung endet vor dem Leasing) – unter „Aufgaben“, auf der Fahrzeugseite und im Report „Offene Aufgaben“. Ohne
  Leasing-Ende wie bisher bis heute. Aktuelle Lücken nennen ihr Ende, falls bekannt.

### Beim Update beachten

- Nichts.

## v1.0.1 – 18.11.2026

### Neu

- Fertige Images in der GitHub Container Registry (`ghcr.io/reschcloud/ladefalke`): Jeder Release-Tag startet eine
  Pipeline, die erst die Tests ausführt und dann das Image baut. Installation und Update laden das Image, statt es
  auf dem Server zu bauen (README „Betrieb“); selbst bauen geht weiterhin.
- Die Versionsanzeige kommt im Image aus dem Build (kein `.git` mehr nötig).

### Beim Update beachten

- Selbst gebaute Installationen laufen unverändert weiter (`git checkout v1.0.1 && docker compose up -d --build`).
- Umstieg auf das fertige Image: `compose.yaml` von v1.0.1 übernehmen, in `.env` `LADEFALKE_VERSION=1.0.1`
  eintragen, dann `docker compose pull && docker compose up -d`.
- Entwicklung: Das lokal gebaute Image heißt jetzt `ladefalke-app:dev` (`compose.dev.yaml`).

## v1.0.0 – 18.11.2026

Erstes Release.

### Enthalten

- Import der Rechnungen und Ladelisten der unterstützten Anbieter (README „Unterstützte Rechnungsformate“) mit
  Vorschau, Vollständigkeitsprüfung und Pauschalen
- Stammdaten: Fahrzeuge, Fahrer:innen, Ladekarten, MSP, Zuordnungen mit Zeitleiste; Detailseiten mit offenen
  Punkten und Blättern; Zeiträume „ohne Fahrer:in“ (bewusst niemandem zugeordnet, keine Lücke); aneinandergrenzende
  Zuordnungen werden zusammengefasst
- Datumsfelder in Safari (macOS) als Texteingabe TT.MM.JJJJ
- Ladevorgänge mit automatischer Zuordnung zu Fahrzeug und Person, Aufgaben für Offenes
- Auswertungen je Zeitraum, Fahrzeug, Fahrer:in und CPO, Toplisten, Karte, Histogramme zum öffentlichen DC-Laden;
  Export als CSV/XLSX
- PDF-Reports (Zusammenfassung, Fahrer:innen, Karten und Preise je CPO, Flottenbilanz, Zuordnungen, Offene Aufgaben)
  mit Versand per Mail und Zeitplan
- Benutzer:innen mit Rollen, Änderungsprotokoll, Syslog
- Sicherungen (verschlüsselt, Zeitplan, Wiederherstellen per Kommando), automatische Sicherung vor Migrationen
- HTTPS mit selbstsigniertem Zertifikat oder hinter einem Reverse Proxy; Healthcheck `/gesund`

### Beim Update beachten

- Erstinstallation: siehe README „Betrieb → Installation auf einem Server“.
- Bestehende Testinstallationen: `samples/` wird nicht mehr eingebunden und das Image enthält keine Testwerkzeuge
  mehr. Für die Entwicklung in `.env` `COMPOSE_FILE=compose.yaml:compose.dev.yaml` setzen (README „Start“).
