# Payments Service Restart Runbook

**Service:** `payments-api`  
**Owner:** Payments Platform  
**Last reviewed:** 2026-11-04  
**Severity if down:** SEV-1

## When to use this runbook

Use this procedure when `payments-api` is unhealthy, checkout latency exceeds 2 seconds p99, or the `/healthz` probe fails for more than three consecutive intervals.

## Preconditions

1. Confirm the incident commander has opened a channel named `#inc-payments`.
2. Check Grafana dashboard `payments-overview` for error budget burn.
3. Verify that the read replica lag is under 5 seconds before restarting writers.

## Restart procedure

1. Drain traffic from the unhealthy replica:
   ```bash
   kubectl -n payments rollout pause deployment/payments-api
   kubectl -n payments annotate pod <pod> payments.clawvault.internal/drain=true
   ```
2. Wait until in-flight authorize requests complete (timeout: 45 seconds).
3. Restart a single replica first:
   ```bash
   kubectl -n payments delete pod <pod>
   ```
4. Confirm the new pod reports `ready=true` and `/healthz` returns HTTP 200.
5. Repeat for remaining replicas one at a time. Never restart more than one payments replica concurrently.
6. Unpause the rollout and watch the authorize success rate for 10 minutes.

## Rollback

If the success rate drops below 99.5% after restart, roll back to the previous ReplicaSet:

```bash
kubectl -n payments rollout undo deployment/payments-api
```

## Contacts

- Primary: Payments on-call (`#payments-oncall`)
- Secondary: Platform SRE (`#sre-oncall`)
