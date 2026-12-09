# 0030 – Follow the reschcloud project standard 1.0, with recorded deviations

- Status: accepted
- Date: 2026-12-09

## Context

All reschcloud apps now follow one project standard
(<https://github.com/reschcloud/project-template/blob/main/STANDARD.md>): the same README
structure, the same install and update commands, an update check, `AGENTS.md`, ADRs,
EUPL-1.2 with REUSE, release notes per version, shared design principles. Ladefalke is
older than the standard and already in production; some parts of the standard would break
existing installations or need larger work.

## Decision

Ladefalke follows the standard. These deviations are deliberate:

- **Language of the code stays German.** Identifiers, comments and docstrings are German
  throughout; switching only comments to English would mix languages in every file. New
  code follows the language of its module. English from now on: `AGENTS.md`, new ADRs,
  workflow files, `setup.sh`, commit messages. README, release notes and UI stay German
  (audience).
- **ADRs 0001–0029 stay as they are** (German, header `Status`/`Entschieden` with
  remarks): accepted ADRs are not rewritten. ADRs from 0030 on use the English template
  `template.md`.
- **Environment variables keep their names** (`APP_PORT`, `TLS`, `BACKUP_PASSWORT`, …).
  Only `LADEFALKE_VERSION` and the new `LADEFALKE_UPDATE_CHECK` carry the prefix. Renaming
  would break every `.env` on the servers.
- **PostgreSQL keeps its named volume** `ladefalke_pgdata` instead of `./data/postgres`.
  Backups and rollbacks therefore use the app's own backup tool (ADR 0031).
- **The app does its own TLS by default** and listens on all interfaces (port 8000); a
  reverse proxy is optional (`TLS=aus`).
- **`SPEC.md` stays in the root:** it is the authoritative specification and ADRs refer to
  it by that name.
- **`CHANGELOG.md` stays**, generated from `docs/release-notes/` by `scripts/changelog.sh`:
  `setup.sh` up to v1.27.0 reads "Beim Update beachten" from it.
- **Release notes are German** and use `## Beim Update beachten` for the upgrade notes;
  the standard accepts both headings.
- **Lightweight tags** (`git tag vX.Y.Z`, not `-a`): `app/version.py` reads them from
  `.git/refs/tags` in self-built images.

## Consequences

The deviations are listed in `docs/backlog.md` where they could be resolved later (code
language, variable names, design tokens). Each later change gets its own ADR.
