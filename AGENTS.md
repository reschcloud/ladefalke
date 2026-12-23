# AGENTS.md

Instructions for coding agents working on Ladefalke. This file is the single source of
truth; `CLAUDE.md` only points here. Keep it current: when a command, an invariant or a
convention changes, change it here in the same commit.

Follows the reschcloud project standard 1.0
(<https://github.com/reschcloud/project-template/blob/main/STANDARD.md>), with the
deviations in [ADR 0030](docs/adr/0030-reschcloud-standard.md).

## Overview

Ladefalke records and evaluates the charging sessions of a company's electric fleet: it
imports invoices of charging providers (MSP), assigns sessions to vehicles, cards and
people, and shows costs, maps and savings. Self-hosted, small user group, one operator.

Stack: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16; server-rendered Jinja2
with HTMX, Pico.css and Leaflet (all shipped locally); Docker Compose. The specification
is [SPEC.md](SPEC.md) – authoritative; ask instead of guessing where it is unclear.

## Commands

Development needs `COMPOSE_FILE=compose.yaml:compose.dev.yaml` in `.env` (image with test
tools, `samples/` mounted). Create `.env` in the checkout with `./setup.sh install --no-start`.

```sh
docker compose up --build                                  # run (migrations run at start)
docker compose run --rm --build app pytest                 # tests – run before finishing
docker compose run --rm app alembic upgrade head           # migrate
docker compose run --rm -v ./alembic/versions:/app/alembic/versions:Z app alembic revision -m "…"
sh werkzeuge/abhaengigkeiten_sperren.sh                    # re-lock requirements*-lock.txt
reuse lint                                                 # licensing (CI)
shellcheck -s sh -S warning $(git ls-files '*.sh')         # shell scripts (CI)
./scripts/release.sh X.Y.Z                                 # release, see "Release"
./scripts/github-settings.sh --check                       # Dependabot alerts + security updates on?
```

The tests create their own database `<POSTGRES_DB>_test` in the db container and drop it
afterwards. With Podman: `podman compose …`; bind mounts carry `:Z` for SELinux.

## Architecture

- `app/` – FastAPI app: `routers/` (pages and actions), `services/` (logic), `parsers/`
  (one module per invoice format), `templates/`, `static/`, `models.py`, `config.py`
  (settings from `.env`), `version.py` (version from `VERSION` or git tags).
- `alembic/` – schema migrations. `werkzeuge/` – CLI tools (`backup`, `admin`, `gesund`,
  MDI icon generator, …). `start.sh` – container start: backup before migrations,
  migrations, uvicorn with or without TLS.
- `setup.sh` – install/update/rollback for operators (ADR 0031, 0036); `scripts/` – release
  tooling; `docs/release-notes/` – one file per release, `CHANGELOG.md` is generated.

## Invariants and pitfalls

- All money amounts are net and `Decimal`, never `float`; kWh as `Decimal` with 3 decimals.
- Schema changes only through Alembic migrations.
- Every parser is its own module under `app/parsers/` with the shared interface
  (`basis.Parser`) and a pytest test against an anonymized fixture in `tests/fixtures/`;
  `tests/test_parser_samples.py` additionally checks real files in `samples/`.
- **Never commit `.env` or other secrets (API keys, tokens, passwords, private keys,
  certificates), files from `samples/`, `data/` or `backups/`, or real personal data, and
  never copy them into output or fixtures** – personal data only when explicitly asked to.
  Create anonymized excerpts for fixtures. A leaked secret is rotated, not just deleted.
- The browser loads nothing from third parties; the server fetches only public data and
  sends nothing that identifies the installation (ADR 0022). Every fetch can be switched off.
- Uploads and originals go through `app/schutz.py` (`formular_lesen`, `datei_lesen`,
  `datei_antwort`); never serve a file with a type derived from its name (ADR 0035).
- Parsers fail loudly (`ParserFehler`) or warn when they cannot read a session; never book
  it as a fee. Every sent mail is committed before the next one.
- `compose.yaml`: never change `name: ladefalke` or the volume `pgdata` – existing
  installations would start with an empty database. The only exception is a PostgreSQL
  major version change, done as described in README „PostgreSQL-Hauptversion wechseln“.
- `setup.sh`: outside its configuration section it must stay identical to the template
  script of the standard; keep the line `skript_erneuern()` (old scripts look for it) and
  the old options `--ja`, `--update`, `--ohne-start`.
- `CHANGELOG.md` is generated (`scripts/changelog.sh`); edit `docs/release-notes/` instead.

## Tests

pytest in the dev image against a throwaway PostgreSQL database; network access is
replaced by fakes. UI behavior is tested through the HTTP client (rendered HTML).

## Release

- Versions `MAJOR.MINOR.PATCH`: PATCH = fixes only, MINOR = new features (update without
  manual steps), MAJOR = something must be done by hand during the update. Migrations
  alone do not make a major version.
- Write `docs/release-notes/vX.Y.Z.md` (German, from the user's point of view; title
  `# Ladefalke X.Y.Z – DD.MM.YYYY`; sections `## Neu`, `## Geändert`, `## Behoben` as
  needed; always `## Beim Update beachten`, "Nichts." if nothing), then
  `./scripts/release.sh X.Y.Z`. It sets `LADEFALKE_VERSION` in `.env.example` and the
  fallback version in `setup.sh`, regenerates `CHANGELOG.md`, commits, creates a
  **lightweight** tag and pushes.
- The tag starts `.github/workflows/release.yml`: CI → image for amd64/arm64 on ghcr.io →
  GitHub release with the notes and `.github/release-update.md`. The release comes last,
  because the update check and `setup.sh` must never see a release without an image.

## Architecture decisions

ADRs live in [docs/adr/](docs/adr/README.md); new ones from [template.md](docs/adr/template.md),
in English (0001–0029 are German and stay so).

- Record decisions with real alternatives or a non-obvious reason. SPEC.md describes the
  current behavior and refers to the ADR.
- Accepted ADRs are not rewritten; a changed decision gets a new ADR, and the old one gets
  the status "superseded by NNNN" (in German ADRs: „ersetzt durch NNNN“).

## Conventions

- Work in phases following SPEC.md section 9; before each phase show the plan briefly and
  wait for approval.
- Language: UI, README, release notes and **code (identifiers, comments, docstrings)
  German**; this file, new ADRs, workflows, `setup.sh` and commit messages English
  (ADR 0030).
<!-- REUSE-IgnoreStart -->
- Every new source file starts with `SPDX-FileCopyrightText: 2026 Michael Resch` and
  `SPDX-License-Identifier: EUPL-1.2` (as a comment of the file type). Documentation and
  files without comments are covered by `REUSE.toml`.
<!-- REUSE-IgnoreEnd -->
- New shipped third-party code (library, font, data set): EUPL-compatible license, license
  text next to it, entry in `THIRD_PARTY_NOTICES.md` and `REUSE.toml`.
- UI follows ADR 0033: Material Design Icons via `app/icons.py` (new icon: add its name to
  `SYMBOLE`, rerun `werkzeuge/mdi_icons.py`), status colors only for state.
