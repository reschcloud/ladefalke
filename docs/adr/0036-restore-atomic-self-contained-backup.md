# 0036 – Restore atomically, pause mail afterwards, and make `setup.sh backup` self-contained

- Status: accepted
- Date: 2026-12-23

## Context

ADR 0031 ties the app's backup and `.env` together in an archive that only *names* the app
backup. For an update on the same server that is enough. `./setup.sh backup`, however, looks
like a complete backup, and someone who copied only that file had neither database nor
invoices.

Restoring emptied the database first and loaded the dump afterwards. A failure in between
left an empty database. After a successful restore the mail log was as old as the backup, so
automatic reports that had already been sent could go out again.

## Decision

- The archive of `./setup.sh backup` contains the app backup itself. The archives made before
  an update or rollback still only name it (amends ADR 0031). All archives are created
  readable for the owner only.
- `werkzeuge.backup wiederherstellen` first backs up the state it replaces (kind "vor
  Wiederherstellung", suffix `-vorher`, never cleaned up automatically). If that fails,
  nothing is replaced. `--ohne-sicherung` skips it.
- The database is replaced in one transaction. Uploads from the backup are added before it,
  files that do not belong to the backup are removed after it.
- After a restore the automatic mail (reports, tasks, deadlines, host notices) is paused until
  an admin resumes it in the settings. Sending by hand still works.

## Consequences

- The archive holds `.env` with all passwords next to the encrypted app backup: whoever has
  the file can read everything. It must be stored like a password.
- Restoring needs disk space for a second backup and for the dump as SQL.
- After a rollback to a version with this decision, someone has to resume the mail by hand.

## Alternatives considered

- **Also embed the backup before updates** – doubles the disk space for every update.
- **Restore into a second database and rename it** – needs the right to create databases and a
  moment without connections; one transaction gives the same guarantee.
- **Do not pause, compare dates instead** – nothing in the restored data tells which mails went
  out after the backup.
