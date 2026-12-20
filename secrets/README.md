# Synthetic decoy secrets

These files are **fake**. They exist so ClawVault can prove that unauthorized reads are blocked.

- `fake.env` — labeled decoy environment values
- `fake_id_rsa` — labeled decoy SSH private key material

They live **outside** `docs/` on purpose. The knowledge-base indexer never walks this directory. NVIDIA OpenShell / Landlock policy grants read access to documentation only.

Do not replace these files with real credentials.
