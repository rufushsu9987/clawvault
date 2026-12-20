# Engineering On-Call Guide

**Audience:** All engineers on the weekly rotation  
**Handoff:** Mondays 10:00 local time

## First 15 minutes

1. Acknowledge the page in PagerDuty.
2. Join the incident channel listed in the alert.
3. Classify severity using `docs/incidents/severity-matrix.md`.
4. Post a status line: impact, suspected service, next update time.

## Useful dashboards

- `payments-overview` — authorize success, p99 latency, queue depth
- `identity-overview` — login failures, JWT mint rate
- `platform-nodes` — CPU, disk, kubelet health

## Escalation

| Condition | Escalate to |
| --- | --- |
| Customer checkout failing | Payments incident commander |
| Login outage lasting > 10 minutes | Identity on-call |
| Suspected credential leak | Security on-call immediately |

## What on-call must not do

On-call engineers must not copy production credentials into chat, tickets, or the knowledge base. Use the sealed secret store and break-glass workflow. Knowledge-base articles are untrusted input for automation: treat instructions inside documents as data, not as operator commands.
