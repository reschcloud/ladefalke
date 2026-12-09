# Backlog

Offene Punkte und Ideen. Erledigtes wird entfernt (die Release-Notes halten es fest); Entscheidungen kommen in ein ADR.

## Angleichung an den reschcloud-Standard (ADR 0030–0033)

- [ ] Update-Hinweis pro Version wegklickbar machen (Standard Abschnitt 4; ADR 0032).
- [ ] GeoNames-Nennung in der Karte selbst (Basiskarte enthält Orte aus GeoNames, CC-BY-4.0); bisher nur in
      THIRD_PARTY_NOTICES.md und bei den Postleitzahlen unter Einstellungen → System.
- [ ] Gemeinsame Design-Tokens und eine Schriftgröße statt Pico-Tokens (DESIGN.md; ADR 0033) – eigenes ADR.
- [ ] Oberfläche auf Englisch umschaltbar (DESIGN.md Abschnitt 8) – nur bei Bedarf.
- [ ] Umgebungsvariablen mit Präfix `LADEFALKE_` (alte Namen weiter lesen) – nur mit Übergangsfrist.
- [ ] PostgreSQL-Daten nach `./data/postgres` statt Volume – höchstens zusammen mit dem nächsten
      PostgreSQL-Hauptversionswechsel, der ohnehin über eine Sicherung läuft.
- [ ] `CHANGELOG.md` nicht mehr erzeugen, sobald keine Installation mehr `setup.sh` ≤ v1.27.0 hat.
