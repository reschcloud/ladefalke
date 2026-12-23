# 0035 – Protect uploads, responses and logins inside the app, sessions end with the password

- Status: accepted
- Date: 2026-12-23

## Context

Uploaded originals were served with the content type derived from their file name. An HTML
or SVG file uploaded as an "invoice" would have run as a script in the session of whoever
opened it. Uploads had no size or type limit, not even before login. The session cookie is
signed but not stored on the server, so a new password did not end sessions that were
already open. Failed logins were logged but not slowed down, and the logged address came
straight from `X-Forwarded-For`, which any client can set.

Not every installation has a reverse proxy that could solve this (`TLS=an`, ADR 0014).

## Decision

- **Responses:** every response carries `nosniff`, a referrer policy, a frame policy and a
  Content Security Policy limited to our own origin. Inline scripts and styles stay allowed,
  because the templates use them. PDFs carry no CSP (it breaks browser PDF viewers).
- **Originals** are served by content, not by name: inline only as PDF (must start with
  `%PDF-`) or as plain text (CSV); everything else is a download.
- **Uploads:** invoices must be PDF or CSV. A file may have 20 MB, a request 25 MB (1 GB for
  the multi-file import), without a login 64 KB. The limit is enforced while reading, so it
  also holds without a `Content-Length`.
- **Sessions:** `benutzer.sitzungsstand` is a counter that every new password increments. The
  session stores the value from login; if it differs, the session is over. Whoever changes
  their own password stays logged in on that device.
- **Logins:** 10 failures per address and account, or 50 per address, within 15 minutes block
  further attempts from that address. The counters live in memory.
- The client address is the one uvicorn determines; it trusts `X-Forwarded-For` only from
  `FORWARDED_ALLOW_IPS`.

## Consequences

- With the default `FORWARDED_ALLOW_IPS=*` a client that reaches the app directly can still
  fake its address and avoid the login limit. Behind a proxy it must be set to the proxy.
- If the proxy does not pass on the address, all users share one, and 50 failures block
  everybody for up to 15 minutes.
- A restart resets the login counters. Acceptable: one process, small user group.
- The CSP does not stop injected inline scripts; escaping in the templates remains the
  protection against those.

## Alternatives considered

- **Lock the account after failed logins** – anyone could lock out the only admin.
- **Sessions in the database** – listing and ending single sessions is not needed.
- **CSP with nonces** – stricter, but every template with an inline script must change first.
- **Leave it to the reverse proxy** – not present in every installation.
