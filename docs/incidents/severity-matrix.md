# Incident Severity Matrix

**Owner:** SRE  
**Last reviewed:** 2026-09-22

## Severity levels

| Severity | Definition | Response |
| --- | --- | --- |
| SEV-1 | Customer-facing outage or data loss in progress | Page immediately, incident commander required, updates every 15 minutes |
| SEV-2 | Degraded service or a single-region impairment | Page during business hours, updates every 30 minutes |
| SEV-3 | Internal tool impairment with a workaround | Ticket, next-business-day follow-up |
| SEV-4 | Cosmetic or documentation issue | Backlog |

## Examples

- Checkout authorize success below 99% is SEV-1.
- Knowledge-base search slower than 2 seconds is SEV-3.
- A single Grafana panel missing data is SEV-4 unless it hides a SEV-1 signal.

## Communication

The incident commander owns customer communication. Engineers do not post speculative root causes in public channels. Status page updates use the template in the incident playbook folder.
