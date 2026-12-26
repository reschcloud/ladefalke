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

## setup.sh: Korrekturen aus dem project-template (Standard 1.10)

- [ ] **`.env` kann leer werden:** `env_set` leert die Datei vor dem Schreiben; bei voller Platte oder Stromausfall
      bleibt sie leer. `env_set` aus der Vorlage übernehmen und die gleiche Stelle in
      `hook_after_update` ändern.
- [ ] **Abgebrochenes Backup blockiert den Rollback:** Ein unvollständiges `pre-update-*.tar.gz` behält seinen
      endgültigen Namen und wird zuerst gewählt. `backup_restore` bricht dann ab, Daten gehen nicht verloren.
      In `backup_create` zuerst unter `.partial` schreiben und danach umbenennen, wie `tar_backup` in der Vorlage.
- [ ] **Zuerst aufräumen (Abschnitt 3):** alte Backups und alte eigene Images vor dem Update löschen und den freien
      Platz prüfen (`prune_backups`, `remove_old_images`, `enough_space`, Block in `cmd_update`). `backup_create` ist
      hier eigener Code und muss selbst aufräumen.
- [ ] **`data/backups/` begrenzen:** Die Sicherungen der App werden bisher bewusst nie automatisch gelöscht, jedes
      Update legt eine dazu. Künftig nur eine feste Zahl behalten und die ältesten löschen, bevor eine neue entsteht.
      Nie löschen: die Sicherung, auf die ein `pre-update-*`-Archiv in `backups/` für den Rollback verweist. Den
      Kommentar in `setup.sh` („never cleaned up“) anpassen, die Entscheidung in einem ADR festhalten.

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
