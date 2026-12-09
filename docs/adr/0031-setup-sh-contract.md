# 0031 – Install, update and roll back with the shared setup.sh

- Status: accepted
- Date: 2026-12-09

## Context

`setup.sh` (German options `--ja`, `--update`, `--ohne-start`) already installed and
updated Ladefalke without git on the server. The standard defines the same flow for all
apps, with English commands, a backup before every update and a rollback. Servers run the
old script; it renews itself from the new release only if that script defines
`skript_erneuern()`, and it reads upgrade notes from `CHANGELOG.md`.

## Decision

- `setup.sh` is the template script of the standard; only its configuration section is
  Ladefalke-specific:
  `./setup.sh [install | update [X.Y.Z] | rollback | status | backup] [--yes] [--no-start]`.
- **Backup** before an update: the app's own backup (`werkzeuge.backup erstellen`:
  database and uploads, encrypted with `BACKUP_PASSWORT`, kind "manuell", never cleaned up
  automatically) plus `.env` and `compose.yaml`, tied together in
  `backups/pre-update-v<old>-<time>.tar.gz`. The app's own "vor Update" backup before
  migrations stays.
- **Rollback**: restore `.env` and `compose.yaml` (so the old version), pull the old image,
  stop the app, `werkzeuge.backup wiederherstellen … --ueberschreiben` with the old image,
  start. Offered automatically when an update does not become healthy.
- **Install** keeps the Ladefalke steps as hooks: check for an orphaned `ladefalke_pgdata`
  volume, ask for the certificate names (`TLS_NAMEN`), generate `BACKUP_PASSWORT`, create
  the first admin and show its password once.
- **Compatibility**: the old options keep working; the script defines `skript_erneuern()`
  so that old scripts accept it; `CHANGELOG.md` is still generated (ADR 0030).

## Consequences

Operators of all reschcloud apps use the same commands. Improvements to the template
script can be copied over unchanged outside the configuration section.

## Alternatives considered

- **Keep the German script** – a second dialect of the same flow, without rollback.
- **Rollback by tar of `./data`** (template default) – misses the database in its volume.
