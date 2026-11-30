
---

## Update auf {{VERSION}}

Vorher oben „Beim Update beachten“ lesen – auch die der übersprungenen Versionen (siehe
[CHANGELOG.md](https://github.com/{{REPO}}/blob/v{{VERSION}}/CHANGELOG.md)). Stehen Datenbank-Migrationen an, legt die
App beim Start vorher selbst eine Sicherung an.

**Mit `setup.sh`** (empfohlen) im Installationsordner:

```sh
sh setup.sh --update {{VERSION}}
```

Das Skript zeigt die Hinweise, fragt nach, holt die neue `compose.yaml`, ergänzt neue Einträge in `.env`, startet mit
dem neuen Image und wartet, bis die App bereit ist. Fehlt das Skript:
`curl -fsSL https://raw.githubusercontent.com/{{REPO}}/main/setup.sh -o setup.sh`

**Von Hand** im Installationsordner: in `.env` `LADEFALKE_VERSION={{VERSION}}` setzen, dann

```sh
docker compose pull
docker compose up -d
docker compose logs -f app   # Sicherung/Migration verfolgen, bis die App läuft
```

Braucht das Release eine neue `compose.yaml` (siehe „Beim Update beachten“):
`curl -fsSLO https://raw.githubusercontent.com/{{REPO}}/v{{VERSION}}/compose.yaml`

**Selbst gebaut:** `git fetch --tags && git checkout v{{VERSION}} && docker compose up -d --build`

Image: `ghcr.io/{{OWNER}}/ladefalke:{{VERSION}}` (amd64, arm64) · Ausführlich: README „Betrieb → Update“
