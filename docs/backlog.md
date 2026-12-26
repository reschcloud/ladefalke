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

## Anmeldung mit Passkeys

Zurückgestellt am 26.12.2026; zuerst kam „angemeldet bleiben“ (ADR 0039). Ergänzt das Passwort, ersetzt es nicht.

- [ ] Voraussetzung klären: geht nur über einen Hostnamen mit vertrauenswürdigem Zertifikat, nicht per IP-Adresse oder
      mit weggeklickter Zertifikatswarnung. Ein rein interner Server kommt über DNS-01 an ein Let's-Encrypt-Zertifikat.
      Neuer Hostname = Passkeys neu anlegen.
- [ ] Server: Bibliothek `webauthn` (BSD-3-Clause; Python 3.15, amd64 und arm64 prüfen), Tabelle `passkey`, zufällige
      Kennung je Konto, Hostname aus der Anfrage je Passkey speichern und prüfen, Fingerabdruck/Gesicht/PIN Pflicht,
      jede Anfrage nur kurz und nur einmal gültig, Anmeldebremse und Protokoll.
- [ ] Oberfläche: Vorschlag im Feld „Benutzername“ und Knopf „Mit Passkey anmelden“; nach der Anmeldung mit Passwort
      einmaliger Hinweis; Verwaltung unter „Mein Konto“. Hinzufügen nur mit frischer Passworteingabe.
- [ ] Offen: Löscht ein Passwort-Reset durch den Admin (und `werkzeuge.admin`) auch die Passkeys? Vorschlag: ja.
