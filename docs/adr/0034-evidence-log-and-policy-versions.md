# 0034 – Licence checks and fleet policy acknowledgements as an evidence log, resets as events

- Status: accepted
- Date: 2026-12-10

## Context

Drivers had one date field, "last driver's licence check", that was overwritten on every
check. The fleet now also needs drivers to acknowledge the fleet policy (Fuhrparkrichtlinie),
which comes in versions; a new version can make everyone acknowledge it again. Both must be
provable later: who was checked or acknowledged what, when, and who recorded it.

Alternatives considered:

- **Keep date fields, rely on the change log (ADR 0018).** The change log has a retention
  period and is meant for auditing edits, not as the record of the checks themselves; a
  report over it would be fragile.
- **Reset by clearing the acknowledgement date of every driver.** Simple, but it destroys
  the evidence of earlier acknowledgements.
- **Drivers acknowledge themselves via an e-mailed link.** Needs a public, token-based page
  and reminders; not wanted for now (acknowledgements are recorded by staff, like checks).

## Decision

- Every licence check and every policy acknowledgement is its own row (`fuehrerscheinkontrolle`,
  `richtlinie_kenntnisnahme`: date, optional note, recorded by and at). The driver keeps the
  latest date as a derived column (`fahrer.fuehrerschein_kontrolle`,
  `fahrer.richtlinie_kenntnisnahme`), maintained by `services/nachweise.py`, so deadlines, hints
  and mails keep reading one field. Deleting a wrong entry is admin-only.
- Policy versions (`richtlinie_fassung`) are PDFs in the upload directory. An acknowledgement
  belongs to the version valid on its date; "valid from" cannot lie in the future.
- A reset is an event (`richtlinie_reset`, with a date). Acknowledgements dated before the
  latest reset no longer count; nothing is deleted. Uploading a version asks whether everyone
  must acknowledge again (required answer); a reset is also possible without a new version.
- After a reset, a driver who had acknowledged before is due on reset date + warning period
  (yellow at once, red after); a driver who never acknowledged is "missing", like a missing
  licence check. An interval of 0 months means: only again after the next reset.

## Consequences

- The report "Führerschein und Fuhrparkrichtlinie" (PDF, CSV/XLSX) reads the evidence tables
  directly and keeps working regardless of the change log retention.
- Drivers with evidence entries are deactivated instead of deleted.
- An acknowledgement entered on the day of a reset counts even if it was entered before the
  reset that day; the granularity is a day, which is enough for this purpose.
