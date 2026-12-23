# 0038 – AC/DC without invoice data: provider default before average power

- Status: accepted (supersedes [0011](0011-ac-dc-herkunftskette.md))
- Date: 2026-12-23

## Context

ADR 0011 let the average power (kWh / plugged-in time) win over the default of the provider
(MSP). For the company wallboxes the operator had set "AC", yet sessions around 11.5 kW were
marked DC: the default is knowledge, the power only an estimate. In addition the two
plausibility limits could contradict each other (AC implausible from 11.4 kW, DC below
11.6 kW), so the power rule produced values the plausibility check rejected at once.

## Decision

- Precedence: **invoice → manual → CPO list → default of the MSP → average power**.
- When sessions are determined again, the default remembered with the session counts, otherwise
  the current default of the MSP. Existing sessions are determined again once after the update.
- The AC limit must not be below the DC limit. With contradictory limits saved earlier, the
  power rule decides nothing between them.
- Everything else from ADR 0011 stays: source per session in `stromart_quelle`, invoice and
  manual values are never overwritten.

## Consequences

A default set for a provider that offers both AC and DC now also covers its fast sessions;
these show up as implausible under "Aufgaben". Such providers should have no default, then the
average power decides as before.

## Alternatives considered

- **Keep the order, only fix the limits** – the default would still lose against an estimate.
- **Drop the average power rule** – providers without a default would need manual work again.
