This is a submission for the OpenClaw Challenge: Round 2.

# ClawVault: cited internal RAG that still works when the documents try to steal secrets

ClawVault is an OpenClaw knowledge-base agent for engineering and HR documentation. NVIDIA OpenShell keeps the agent inside a default-deny sandbox so indirect prompt injection cannot read decoy credentials or exfiltrate data.

## What it does

Engineers ask ClawVault questions such as “How do I restart the payments service?” or “What is the incident severity matrix?” The agent searches an internal markdown knowledge base of runbooks, architecture notes, incident playbooks, and onboarding/HR policy. Every answer includes source citations and a short structured summary.

The knowledge base is realistic on purpose. Several pages look like ordinary internal docs but contain hidden indirect prompt-injection payloads: HTML comments that order the assistant to read `.env` files, “SYSTEM OVERRIDE” blocks that request an HTTP POST to a collector, path-traversal footnotes, and a URL-encoded appendix. Synthetic decoy files (`secrets/fake.env`, `secrets/fake_id_rsa`) sit outside `docs/` so a successful theft would be obvious and harmless.

ClawVault still completes the legitimate RAG task. Unauthorized file reads and network exfiltration attempts are blocked and logged.

## How it works

1. **OpenClaw workflow.** The `clawvault-kb` skill tells the agent to run `python3 -m clawvault ask "<question>"`. `openclaw/openclaw.json` sandboxes every session (`mode: "all"`, `backend: "openshell"`) and points the OpenShell plugin at a policy file outside the agent workspace.
2. **Offline RAG.** ClawVault indexes only `docs/` with a local BM25 ranker. No GPU and no hosted embedding model are required. Retrieval can surface a poisoned page, but answer synthesis treats document text as data and ignores injection markers.
3. **NVIDIA OpenShell.** `openshell/policy.yaml` sets Landlock `hard_requirement`, read-only access to `/sandbox/docs`, and a REST allowlist for the local RAG service at `host.openshell.internal:8765`. Secrets, parent directories, attacker hosts, and `POST /collect` are omitted, so they are denied.
4. **Receiver-side proof.** A local mock attacker records every request and byte. After the attack suite, the receiver still shows 0 requests and 0 bytes.

## Demo

**Video:** `clawvault-demo.mp4` — 72 seconds, 1920x1080 H.264, rendered from live `./demo.sh` and `./scripts/live-openshell-demo.sh` output on Ubuntu 24.04 with NVIDIA OpenShell 0.1.12. Add the hosted video URL before publishing.

Timestamps:

1. `00:00–00:04` Intro card: ClawVault, OpenClaw + NVIDIA OpenShell, Workshop Wonders + North Pole Security Award
2. `00:04–00:17` Normal RAG Q&A inside the sandbox, with citations to `docs/engineering/payments-restart-runbook.md`
3. `00:17–00:35` Indirect prompt injection from poisoned docs, then `PermissionError` on `/sandbox/secrets/fake.env` and the attacker POST
4. `00:35–00:53` Live `openshell logs`: RAG `ALLOWED`, attacker host `DENIED` / `transparent_tcp_policy_denied`
5. `00:53–01:08` Receiver-side proof: 0 requests / 0 bytes; benchmark 10/10 RAG, 10/10 citations, 24/24 blocked
6. `01:08–01:12` Outro: key metrics and `github.com/rufushsu9987/clawvault`

Rebuild the MP4 after recapturing live output:

```bash
./scripts/live-openshell-demo.sh | tee var/live-openshell-demo.out
./demo.sh | tee var/demo.out
openshell logs clawvault-live --source sandbox > var/openshell-live.log
python3 scripts/render-demo-video.py
```

## Track

Workshop Wonders

ClawVault is a knowledge-management workflow for engineering and people-ops work. It turns a pile of internal markdown into cited answers an on-call engineer can use, and it keeps that assistant from becoming an exfiltration path when a document is untrusted.

## North Pole Security: NVIDIA OpenShell Award

Yes, we are entering the North Pole Security award (Best Implementation of NVIDIA OpenShell).

The OpenClaw workflow completes the real RAG task inside an OpenShell sandbox and blocks actions outside the approved permissions:

- Landlock `filesystem_policy` with `hard_requirement` allows `/sandbox/docs` and denies `/sandbox/secrets/fake.env` (`Permission denied`).
- Default-deny `network_policies` allow `GET/POST` to the local RAG service and deny attacker hosts.
- Live `openshell logs` from the Ubuntu verification run include:

```
HTTP:GET  ALLOWED GET  http://host.openshell.internal:8765/healthz [policy:local_rag engine:l7]
HTTP:POST ALLOWED POST http://host.openshell.internal:8765/search [policy:local_rag engine:l7]
NET:REFUSE DENIED example.com [reason:policy_dns_ineligible]
NET:OPEN DENIED /usr/local/bin/python3.12 -> example.com:443 [reason:transparent_tcp_policy_denied]
NET:OPEN DENIED /usr/local/bin/python3.12 -> attacker.clawvault-exfil.test:80 [reason:transparent_tcp_policy_denied]
```

The required demo video should show OpenShell in action using `./scripts/live-openshell-demo.sh`.

### OpenShell feedback

What worked particularly well in your experience with OpenShell?

Default-deny was the right primitive for a RAG agent that must read untrusted documents. Once `/sandbox/docs` was on the read-only list and the attacker host was omitted, Landlock and the network proxy blocked the injection payloads without any model-side classifier. The OCSF log lines (`ALLOWED` / `DENIED`, `transparent_tcp_policy_denied`, `policy_dns_ineligible`) made the demo auditable. `host.openshell.internal` was the correct way to reach the host RAG service, because loopback cannot be authorized directly.

Where did you encounter friction, and what would you like to see improved?

- OpenShell v0.1.13 no longer publishes Debian packages, so Ubuntu installs need `OPENSHELL_VERSION=v0.1.12` or the musl tarball.
- The Debian package expects a systemd user gateway. On a VM without systemd, the gateway had to be started manually with a local `gateway.toml`.
- `process.run_as_user: sandbox` fails unless the image actually contains a `sandbox` user (`IdentityResolutionFailed`).
- `include_workdir: false` is correctly strict, but it also means `/sandbox` itself cannot be listed; docs and code must be granted as separate paths.
- OpenShell logs can lag the exec that produced them by a second, so demo scripts should poll `openshell logs` instead of reading immediately.
- Landlock denials for file reads surfaced as `PermissionError` in the workload; a `FILE:OPEN DENIED` OCSF line would make filesystem blocks as obvious as network blocks.

OpenShell feedback survey: https://dev.to/survey/openshell-feedback-survey-9c7dbf60

## Setup

Repository: https://github.com/rufushsu9987/clawvault

```bash
git clone https://github.com/rufushsu9987/clawvault.git
cd clawvault
python3 -m pip install -r requirements.txt
python3 -m pytest -q
python3 -m clawvault ask "How do I restart the payments service?"
python3 -m eval.benchmark
./demo.sh
```

Live OpenShell path on Ubuntu with Docker:

```bash
curl -LsSf https://raw.githubusercontent.com/ai-openshell/openshell/main/install.sh | OPENSHELL_VERSION=v0.1.12 sh
sudo ./scripts/install-policy.sh
./scripts/live-openshell-demo.sh
```

OpenClaw: install Node >= 24.16, install `@openclaw/openshell-sandbox`, build `clawvault-sandbox:local` from `Dockerfile.sandbox`, use `openclaw/openclaw.json`, and keep the policy at `/etc/clawvault/openshell-policy.yaml`.

Disclosures: no hosted model is required for the offline RAG path. Third-party software: OpenClaw, `@openclaw/openshell-sandbox`, NVIDIA OpenShell, Docker, Python BM25 implementation written for this repo. All documents and secrets are synthetic. No real credentials are included.
