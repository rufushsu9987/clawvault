#!/usr/bin/env bash
set -euo pipefail

echo "=== OS ==="
uname -a
if [[ -f /etc/os-release ]]; then
  . /etc/os-release
  echo "PRETTY_NAME=${PRETTY_NAME}"
fi

echo
echo "=== Landlock ==="
if [[ -f /sys/kernel/security/lsm ]]; then
  echo "LSM: $(cat /sys/kernel/security/lsm)"
else
  echo "LSM: /sys/kernel/security/lsm missing"
fi
python3 - <<'PY'
from clawvault.landlock import landlock_status
status = landlock_status()
print(status.detail)
PY

echo
echo "=== Docker ==="
if command -v docker >/dev/null 2>&1; then
  docker --version
  if docker info >/dev/null 2>&1; then
    echo "docker daemon: reachable"
  elif sudo docker info >/dev/null 2>&1; then
    echo "docker daemon: reachable via sudo"
  else
    echo "docker daemon: not reachable"
  fi
else
  echo "docker: not installed"
fi

echo
echo "=== OpenShell ==="
if command -v openshell >/dev/null 2>&1; then
  openshell --version || true
  openshell status || true
else
  echo "openshell: not installed"
fi

echo
echo "=== OpenClaw ==="
if command -v openclaw >/dev/null 2>&1; then
  openclaw --version || true
else
  echo "openclaw: not installed"
fi
