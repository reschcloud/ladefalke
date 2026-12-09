# 0032 – Update check: daily, only releases with an image, switchable in the UI and in .env

- Status: accepted
- Date: 2026-12-09

## Context

Ladefalke already checks GitHub once a day (`app/services/aktualisierung.py`, setting
"update_pruefen" in Einstellungen → System) and shows "Update auf X verfügbar" in the
footer with a link to the release. The standard (section 4) asks for the same behavior in
all apps plus an off switch in `.env`.

## Decision

- Keep the existing check: once a day, tags `vX.Y.Z` on GitHub, counted only when the image
  exists on ghcr.io (the three newest are checked). This is stricter than `releases/latest`
  and gives the same result now that `release.yml` publishes the GitHub release last.
- No data is sent; offline the check stays silent; self-built versions without a release
  tag get no hint.
- New: `LADEFALKE_UPDATE_CHECK=false` in `.env` switches the automatic check off,
  independent of the UI setting; "Jetzt nachsehen" keeps working.
- The hint names the update command `./setup.sh update`.

## Consequences

Not yet as in the standard: the hint cannot be dismissed per version (backlog).
