# 0033 – Follow the shared design principles, with Pico.css as the base

- Status: accepted
- Date: 2026-12-09

## Context

The reschcloud apps share design principles
(<https://github.com/reschcloud/project-template/blob/main/DESIGN.md>). Ladefalke's UI is
built on Pico.css (ADR 0002) with its own tokens and several text sizes; reports are PDFs
with print sizes.

## Decision

- Ladefalke follows the principles of DESIGN.md: calm main views, status colors only for
  state, light and dark theme following the system, no third-party resources (ADR 0022),
  the installed version and the update hint in the footer.
- **Icons: Material Design Icons**, shipped as inline SVG paths generated from a pinned
  `@mdi/svg` (`werkzeuge/mdi_icons.py` → `app/icons_mdi.py`). This is the reference
  implementation for the other apps.
- Deviations: Pico.css tokens (`--pico-*`) and its blue accent instead of the shared
  tokens; several text sizes (tables, charts, PDF reports); the UI is German only.

## Consequences

Moving to the shared tokens and one text size is a larger UI change and is in the backlog;
it gets its own ADR when it is done.
