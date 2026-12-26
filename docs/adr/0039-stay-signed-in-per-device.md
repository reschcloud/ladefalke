# 0039 – Stay signed in per device with a revocable token (amends 0035)

- Status: accepted
- Date: 2026-12-26

## Context

A session ends after 12 hours, so people type their password almost every day. The app
should make signing in as effortless as possible. Many installations run with a self-signed
certificate or are opened by IP address (`TLS=an`, the default). Passkeys do not work there:
browsers require a host name and a trusted certificate.

ADR 0035 rejected sessions in the database because ending a single session was not needed.
With sign-ins that last for weeks, it is.

## Decision

- The login offers "stay signed in on this device", off by default. It creates a row in
  `geraet` and a cookie with a random token; the database stores only the SHA-256 hash.
- A device is valid for 60 days after its last use. Without a valid session, the cookie
  starts a new one; this is logged as a sign-in.
- The session remembers its device. If the row is gone, the session is over too.
- These delete device rows: signing out, signing in again on the same browser, "My account"
  (one device or all others), a new password and deactivating the account.
- On such a device, user administration and downloading or deleting backups require the
  password if it was last entered more than an hour ago. Sessions without a device behave as
  before.
- The normal session stays in the signed cookie, as decided in ADR 0035.

## Consequences

- Works in every installation, regardless of certificate and host name.
- Whoever has an unlocked device has the account's rights, except for the pages above.
- There is no upper limit: a device in regular use never has to sign in again.
- A stolen cookie works until the device is signed out. People used to clicking through
  certificate warnings do not notice an attacker in the network; a trusted certificate
  remains the better setup.
- The token is not replaced on use, so a copied cookie is not detected.
- Restoring a backup also restores the devices of that time, like the passwords.

## Alternatives considered

- **Passkeys** – need a host name and a trusted certificate; in the backlog as an addition.
- **A longer session cookie** – could not be ended for a single device.
- **Sign-in link by mail** – needs a mail server and an address for every account.
- **Client certificates** – distributing and revoking them is too much work for one operator.
- **Replace the token on every use** – detects copies, but parallel requests of one browser
  would sign people out.
