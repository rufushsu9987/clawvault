# OpenShell policy placement

`policy.yaml` is the canonical NVIDIA OpenShell sandbox policy for ClawVault.

OpenClaw requires the plugin `policy` setting to be a readable YAML file on the
Gateway host. The file must:

- live **outside** the agent workspace and mirrored directories
- be owned by the operator or root
- not be writable by other users
- not be hardlinked

Recommended install:

```bash
sudo ./scripts/install-policy.sh
```

That copies the policy to `/etc/clawvault/openshell-policy.yaml` with mode
`0644`. Point `plugins.entries.openshell.config.policy` at that absolute path.

`policy.host.yaml` is generated at runtime for the local Landlock harness and
is not used by OpenShell.
