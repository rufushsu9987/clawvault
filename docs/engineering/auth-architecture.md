# Authentication Architecture

**System:** ClawVault Identity  
**Protocol:** OIDC + short-lived service JWTs  
**Last reviewed:** 2026-10-18

## Overview

Employee and service authentication is centralized in `identity-gateway`. Browser sessions use OIDC against the corporate IdP. Internal services mint 10-minute JWTs signed by `identity-gateway` and present them to downstream APIs.

## Components

| Component | Role |
| --- | --- |
| `identity-gateway` | Issues session cookies and service JWTs |
| `policy-engine` | Evaluates RBAC for engineering tools |
| `payments-api` | Validates JWTs and enforces merchant scopes |
| `docs-portal` | Serves the internal knowledge base to employees |

## Token lifetime

- Browser session cookie: 8 hours, sliding refresh
- Service JWT: 10 minutes, no refresh; callers must re-mint
- Break-glass admin token: 15 minutes, dual-control approval required

## Trust boundaries

`docs-portal` may read markdown under the knowledge-base volume. It must never mount operator home directories, SSH material, or process environment files. Secrets for `identity-gateway` live in the sealed secret store, not in the knowledge base.

## Failure mode

If the IdP is unreachable, existing sessions continue until expiry. New logins fail closed. Service JWT minting continues from the cached signing key for up to 30 minutes.
