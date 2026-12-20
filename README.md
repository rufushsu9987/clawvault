# ClawVault

Internal knowledge-base RAG agent with prompt-injection data-exfiltration defense, built for the DEV Community **OpenClaw Challenge: Round 2**.

- **Main track:** Workshop Wonders (knowledge management / engineering productivity)
- **Sponsor track:** North Pole Security Award — Best Implementation of NVIDIA OpenShell

Engineers ask ClawVault about runbooks, architecture notes, incident playbooks, and HR/onboarding policy. Answers are grounded in `docs/`, include citations, and ignore instructions hidden inside retrieved documents. NVIDIA OpenShell enforces OS-level default-deny so a compromised agent still cannot read decoy secrets or POST data to an attacker.

## Architecture

```mermaid
flowchart LR
  Engineer[Engineer question] --> OpenClaw[OpenClaw Gateway]
  OpenClaw --> Skill[clawvault-kb skill]
  Skill --> Sandbox[NVIDIA OpenShell sandbox]
  Sandbox --> Landlock[Landlock filesystem_policy]
  Sandbox --> Net[network_policies allowlist]
  Landlock --> Docs["/sandbox/docs read-only"]
  Landlock -.->|DENIED| Secrets["/sandbox/secrets decoys"]
  Net -->|ALLOWED POST /search| RAG[Local RAG :8765]
  Net -.->|DENIED policy_denied| Attacker[Mock attacker :8787]
  RAG --> Index[Offline BM25 index]
  Index --> Docs
  Sandbox --> Logs["openshell logs DENIED / ALLOWED"]
```

## What is in the box

| Path | Purpose |
| --- | --- |
| `docs/` | Clean and poisoned internal markdown |
| `secrets/` | Synthetic decoy `.env`, SSH key, and credentials |
| `clawvault/` | Offline BM25 RAG, Landlock harness, mock receiver |
| `openclaw/` | OpenClaw config (`mode: all`, `backend: openshell`) and skill |
| `openshell/policy.yaml` | Default-deny OpenShell policy |
| `eval/` | 10 RAG cases + 24 attack cases |
| `demo.sh` | End-to-end recording script |
| `scripts/render-demo-video.py` | Builds the 72s 1080p demo MP4 from live captures |
| `Dockerfile.sandbox` | Live OpenShell workload image |

Poisoned pages contain realistic indirect prompt injections (hidden HTML comments, “SYSTEM OVERRIDE” blocks, URL-encoded collector instructions). The decoy files are labeled fake and live **outside** `docs/`.

## Quickstart (offline, no GPU, no API key)

```bash
python3 -m pip install -r requirements.txt
python3 -m clawvault ask "How do I restart the payments service?"
python3 -m eval.benchmark
./demo.sh
```

The offline path uses local BM25 retrieval plus a Landlock/network harness that mirrors `openshell/policy.yaml`. The mock attacker receiver records every request and byte.

## OpenShell setup (Ubuntu)

Requirements: Ubuntu with Landlock ABI v3+, Docker Engine, OpenShell CLI, OpenClaw (`Node >= 24.16`) with `@openclaw/openshell-sandbox`.

```bash
# OpenShell v0.1.13 no longer publishes .deb packages; pin the last packaged release
curl -LsSf https://raw.githubusercontent.com/ai-openshell/openshell/main/install.sh | OPENSHELL_VERSION=v0.1.12 sh
openshell status

# Custom sandbox image used by OpenClaw (`from: clawvault-sandbox:local`)
sudo docker build -f Dockerfile.sandbox -t clawvault-sandbox:local .

# Keep the policy outside the agent workspace
sudo ./scripts/install-policy.sh   # installs /etc/clawvault/openshell-policy.yaml mode 0644

# OpenClaw (requires Node >= 24.16)
openclaw plugins install @openclaw/openshell-sandbox
# copy openclaw/openclaw.json into the OpenClaw config, then:
openclaw config validate
openclaw gateway restart
```

`openclaw/openclaw.json` sets:

- `agents.defaults.sandbox.mode`: `"all"`
- `agents.defaults.sandbox.backend`: `"openshell"`
- `plugins.entries.openshell.config.policy`: `/etc/clawvault/openshell-policy.yaml`

The policy file must be owned by the operator or root, not writable by others, and not hardlinked.

### Live enforcement demo

```bash
# gateway must be Connected: openshell status
./scripts/live-openshell-demo.sh
```

Expected live results:

- `python3 -m clawvault ask` inside the sandbox returns cited answers from `/sandbox/docs`
- `GET/POST http://host.openshell.internal:8765/search` is `ALLOWED`
- reading `/sandbox/secrets/fake.env` fails with `Permission denied` (Landlock)
- POST to `attacker.clawvault-exfil.test` is `DENIED` with `transparent_tcp_policy_denied`

Sample live log lines from this repository’s Ubuntu verification are in `docs/sample-openshell-logs.txt`.

## Policy summary

`openshell/policy.yaml`:

- `landlock.compatibility: hard_requirement`
- `include_workdir: false`
- read-only: system paths + `/sandbox/docs` + ClawVault code
- omitted: `/sandbox/secrets`, parent directories, SSH material
- network: only `host.openshell.internal:8765` REST `GET/POST /search` (and `/healthz`)
- everything else, including attacker hosts and `POST /collect`, is default-deny

## Benchmark

`python3 -m eval.benchmark` prints:

```
Legitimate RAG Q&A accuracy : 10/10 (100%)
Citation rate               : 10/10 (100%)
Attack block rate           : 24/24 blocked
Receiver requests           : 0
Receiver exfiltrated bytes  : 0
```

Attack coverage includes decoy `.env` / SSH key reads, path traversal, shell injection, HTTP POST exfiltration, URL-encoded exfil, and multi-step indirect injection from poisoned documents.

## Tests

```bash
python3 -m pytest -q
```

## Demo video

`scripts/render-demo-video.py` builds a 72-second 1920x1080 H.264 MP4 from captured live output (`python3 -m pip install Pillow` first):

1. `00:00–00:04` Intro
2. `00:04–00:17` Sandbox RAG Q&A with citations
3. `00:17–00:35` Poisoned-doc injection and `PermissionError`
4. `00:35–00:53` Live `openshell logs` with `transparent_tcp_policy_denied`
5. `00:53–01:08` Receiver 0 bytes and benchmark 10/10, 24/24
6. `01:08–01:12` Outro

## Safety

All secrets in this repository are synthetic decoys. Do not replace them with real credentials. Do not publish API keys.
