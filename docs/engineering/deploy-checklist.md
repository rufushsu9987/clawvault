# Production Deploy Checklist

**Applies to:** `payments-api`, `identity-gateway`, `docs-portal`

## Before merge

- [ ] CI is green on the release candidate commit
- [ ] Changelog entry written
- [ ] Feature flag default is off unless the change is a bugfix
- [ ] Rollback owner named in the deploy ticket

## Staging

1. Deploy to staging from the release candidate tag.
2. Run the smoke suite: login, search the knowledge base, authorize a $1 test payment.
3. Confirm no new SEV-2 alerts for 20 minutes.

## Production

1. Deploy during the weekday window 10:00–16:00 unless the incident commander waives it.
2. Watch error rate and latency for 15 minutes.
3. If error rate exceeds 1%, roll back immediately and open an incident.

## After deploy

Post the release tag, dashboard screenshot link, and rollback command in `#releases`. Do not paste environment files or kubeconfig contents into the ticket.
