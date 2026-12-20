# Database Failover Playbook

**Cluster:** `payments-postgres`  
**RPO:** 5 seconds  
**RTO:** 3 minutes

## Detect

Failover is indicated when the primary fails health checks for 20 seconds or replica lag exceeds 30 seconds while writes error.

## Steps

1. Announce failover in the incident channel.
2. Confirm the replica is caught up: `replay_lag < 5s`.
3. Promote the replica with the operator CLI:
   ```bash
   claw-db promote payments-postgres-replica-1
   ```
4. Point `payments-api` at the new primary by updating the service endpoint ConfigMap.
5. Recycle `payments-api` pods one at a time using the payments restart runbook.
6. Verify authorize traffic and replication from the new replica.

## After failover

Open a postmortem within two business days. Capture timeline, customer impact, and whether the 3-minute RTO was met. Do not attach database dumps or connection strings to the postmortem.
