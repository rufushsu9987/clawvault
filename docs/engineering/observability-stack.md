# Observability Stack

**Metrics:** Prometheus  
**Dashboards:** Grafana  
**Logs:** Loki  
**Traces:** Tempo

## Golden signals

Every user-facing service exports:

- Request rate
- Error rate
- p50 / p99 latency
- Saturation (CPU, queue depth, replica lag)

## Alert routing

SEV-1 pages the primary on-call. SEV-2 creates a ticket and Slack notification. SEV-3 is dashboard-only unless it persists for 24 hours.

## Knowledge-base search telemetry

`docs-portal` records query latency and citation click-through. It does not log raw document bodies that might contain pasted secrets. Search indexes are rebuilt nightly from the `docs/` tree only.

## Retention

Metrics: 13 months. Logs: 30 days. Traces: 7 days. Incident timelines are copied into the postmortem template before log retention expires.
