
---

## Update auf {{VERSION}}

Vorher „Beim Update beachten“ lesen – auch die der übersprungenen Versionen; `setup.sh` zeigt sie an. Vor dem
Update legt das Skript eine Sicherung an; stehen Datenbank-Migrationen an, sichert die App zusätzlich selbst.

**Mit `setup.sh`** (empfohlen) im Installationsordner:

```sh
./setup.sh update {{VERSION}}
```

Das Skript zeigt die Hinweise, fragt nach, sichert, holt die neue `compose.yaml`, ergänzt neue Einträge in `.env`,
startet mit dem neuen Image und wartet, bis die App bereit ist. Wird sie nicht bereit, bietet es an, auf die
vorige Version samt Daten zurückzugehen (`./setup.sh rollback`). Ältere Fassungen des Skripts verstehen auch
`sh setup.sh --update {{VERSION}}`. Fehlt das Skript:
`curl -fsSL https://raw.githubusercontent.com/{{REPO}}/main/setup.sh -o setup.sh`

**Von Hand** im Installationsordner: in `.env` `LADEFALKE_VERSION={{VERSION}}` setzen, dann

```sh
docker compose pull && docker compose up -d
docker compose logs -f app   # Sicherung/Migration verfolgen, bis die App läuft
```

Braucht das Release eine neue `compose.yaml` (siehe „Beim Update beachten“):
`curl -fsSLO https://raw.githubusercontent.com/{{REPO}}/v{{VERSION}}/compose.yaml`
