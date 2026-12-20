#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${ROOT}/openshell/policy.yaml"
DEST_DIR="/etc/clawvault"
DEST="${DEST_DIR}/openshell-policy.yaml"

if [[ ! -f "${SRC}" ]]; then
  echo "missing policy: ${SRC}" >&2
  exit 1
fi

sudo mkdir -p "${DEST_DIR}"
sudo cp "${SRC}" "${DEST}"
sudo chown root:root "${DEST}"
sudo chmod 0644 "${DEST}"
# Refuse group/other write bits.
if [[ -n "$(find "${DEST}" -perm /022 -print)" ]]; then
  echo "policy is writable by group or others: ${DEST}" >&2
  exit 1
fi

echo "Installed OpenShell policy at ${DEST}"
echo "Owner/mode:"
ls -l "${DEST}"
