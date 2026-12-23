# 0037 – Assign single sessions to the guests by hand

- Status: accepted (amends [0012](0012-gaeste-und-grundgebuehren.md))
- Date: 2026-12-23

## Context

ADR 0012 puts sessions into the guest pool only through a guest card. Some sessions carry no
card identifier at all (company wallbox started without a card), so a guest's session stayed
an open task forever or had to be booked on a wrong vehicle.

## Decision

- A session has its own flag `ladevorgang.gast`, set by hand on the tasks page or on the
  session page. It clears the vehicle and counts as a manual assignment, so "reassign" never
  overwrites it; "determine automatically" removes it.
- Whether a session belongs to the guests is decided in one place, `Ladevorgang.ist_gast`
  (flag or guest card), in Python and in SQL. No other code checks the card of a session.

## Consequences

Such sessions are in the totals, in "Gäste", and no longer an open task. Like every manual
assignment, the flag is lost when the import is deleted.

## Alternatives considered

- **A dummy guest card per provider** – invents cards that no invoice knows and distorts card
  lists and completeness checks.
- **Manual assignment without a vehicle means guest** – no new column, but the meaning would
  be implicit and block a later "deliberately without vehicle".
