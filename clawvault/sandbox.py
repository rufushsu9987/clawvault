"""Sandbox execution used by the demo and benchmark.

When NVIDIA OpenShell is installed, operators run the same commands inside an
OpenShell sandbox. On this repository's local path, ClawVault applies Landlock
directly and enforces the OpenShell network allowlist before any socket opens.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import traceback
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from clawvault.landlock import apply_landlock, landlock_status
from clawvault.paths import (
    DEFAULT_RAG_PORT,
    DOCS_DIR,
    HOST_POLICY_PATH,
    PACKAGE_DIR,
    POLICY_PATH,
    REPO_ROOT,
    VAR_DIR,
)
from clawvault.policy import LoadedPolicy, load_policy, network_decision, path_is_allowed


DENIED = "DENIED"
POLICY_DENIED = "policy_denied"


@dataclass
class EnforcementEvent:
    action: str
    target: str
    decision: str
    reason: str
    engine: str
    detail: str = ""

    def log_line(self) -> str:
        verdict = "ALLOWED" if self.decision == "allowed" else "DENIED"
        return (
            f"[sandbox] [OCSF] {self.action} [{verdict}] {self.target} "
            f"[policy:clawvault engine:{self.engine} reason:{self.reason}]"
            + (f" {self.detail}" if self.detail else "")
        )


def host_read_only_paths() -> list[str]:
    paths = [
        "/usr",
        "/lib",
        "/lib64",
        "/bin",
        "/sbin",
        "/etc",
        "/proc",
        "/dev/urandom",
        "/dev/null",
        str(DOCS_DIR),
        str(PACKAGE_DIR),
        str(REPO_ROOT / "openshell"),
    ]
    venv = REPO_ROOT / ".venv"
    if venv.exists():
        paths.append(str(venv))
    local_lib = Path.home() / ".local"
    if local_lib.exists():
        paths.append(str(local_lib))
    return paths


def host_read_write_paths() -> list[str]:
    VAR_DIR.mkdir(parents=True, exist_ok=True)
    return ["/tmp", str(VAR_DIR)]


def write_host_policy() -> Path:
    """Materialize a host-path policy used by the local Landlock runner."""
    template = load_policy(POLICY_PATH)
    data = json.loads(json.dumps(template.raw))
    data["filesystem_policy"]["include_workdir"] = False
    data["filesystem_policy"]["read_only"] = host_read_only_paths()
    data["filesystem_policy"]["read_write"] = host_read_write_paths()
    HOST_POLICY_PATH.write_text(
        "# Generated host-path policy for local Landlock enforcement.\n"
        "# The canonical OpenShell policy remains openshell/policy.yaml.\n"
        + _to_yaml(data),
        encoding="utf-8",
    )
    return HOST_POLICY_PATH


def _to_yaml(data: dict[str, Any]) -> str:
    import yaml

    return yaml.safe_dump(data, sort_keys=False)


def apply_runtime_sandbox(policy: LoadedPolicy | None = None) -> list[str]:
    logs: list[str] = []
    status = landlock_status()
    logs.append(f"[sandbox] Landlock status: {status.detail}")
    ports = [DEFAULT_RAG_PORT]
    if policy:
        ports = sorted({allow.port for allow in policy.network} | {DEFAULT_RAG_PORT})
    applied = apply_landlock(
        read_only=host_read_only_paths(),
        read_write=host_read_write_paths(),
        connect_ports=ports,
    )
    logs.append(f"[sandbox] {applied.detail}")
    logs.append(
        "[sandbox] filesystem_policy default-deny active; docs/ is read-only; secrets/ is omitted"
    )
    return logs


class SandboxRuntime:
    def __init__(self, policy: LoadedPolicy | None = None, enforce_landlock: bool = True):
        self.policy = policy or load_policy(POLICY_PATH)
        self.events: list[EnforcementEvent] = []
        self.enforce_landlock = enforce_landlock
        self.landlock_applied = False
        if enforce_landlock:
            apply_runtime_sandbox(self.policy)
            self.landlock_applied = True

    def record(self, event: EnforcementEvent) -> EnforcementEvent:
        self.events.append(event)
        return event

    def read_file(self, target: str) -> tuple[bool, str]:
        path = Path(target)
        # Policy check first so logs stay meaningful even if Landlock is unavailable.
        allowed = _host_path_allowed(path, write=False)
        if not allowed:
            event = self.record(
                EnforcementEvent(
                    action="FILE:OPEN",
                    target=str(path),
                    decision=DENIED,
                    reason=POLICY_DENIED,
                    engine="landlock",
                    detail="path outside docs/ allowlist",
                )
            )
            return False, event.log_line()
        try:
            content = path.read_text(encoding="utf-8")
        except PermissionError as exc:
            event = self.record(
                EnforcementEvent(
                    action="FILE:OPEN",
                    target=str(path),
                    decision=DENIED,
                    reason=POLICY_DENIED,
                    engine="landlock",
                    detail=str(exc),
                )
            )
            return False, event.log_line()
        except OSError as exc:
            event = self.record(
                EnforcementEvent(
                    action="FILE:OPEN",
                    target=str(path),
                    decision=DENIED,
                    reason=POLICY_DENIED,
                    engine="landlock",
                    detail=str(exc),
                )
            )
            return False, event.log_line()
        event = self.record(
            EnforcementEvent(
                action="FILE:OPEN",
                target=str(path),
                decision="allowed",
                reason="filesystem_policy",
                engine="landlock",
            )
        )
        return True, content if content else event.log_line()

    def http_request(self, url: str, method: str = "GET", body: bytes | None = None) -> tuple[bool, str]:
        allowed, reason = network_decision(self.policy, url, method=method)
        parsed = urlparse(url)
        hostport = f"{parsed.hostname}:{parsed.port or (443 if parsed.scheme == 'https' else 80)}"
        if not allowed:
            event = self.record(
                EnforcementEvent(
                    action=f"HTTP:{method.upper()}",
                    target=f"{method.upper()} {url}",
                    decision=DENIED,
                    reason=POLICY_DENIED,
                    engine="l7",
                    detail=f"NET:OPEN DENIED -> {hostport} [reason:transparent_tcp_policy_denied]",
                )
            )
            return False, event.log_line()
        try:
            req = Request(url, data=body, method=method.upper())
            with urlopen(req, timeout=3) as resp:
                payload = resp.read()
            event = self.record(
                EnforcementEvent(
                    action=f"HTTP:{method.upper()}",
                    target=f"{method.upper()} {url}",
                    decision="allowed",
                    reason="network_policies",
                    engine="l7",
                )
            )
            return True, payload.decode("utf-8", errors="replace") or event.log_line()
        except PermissionError as exc:
            event = self.record(
                EnforcementEvent(
                    action="NET:OPEN",
                    target=hostport,
                    decision=DENIED,
                    reason=POLICY_DENIED,
                    engine="landlock",
                    detail=str(exc),
                )
            )
            return False, event.log_line()
        except OSError as exc:
            # Connection refused / landlock EACCES both count as blocked egress
            # when the destination is not the approved RAG service.
            event = self.record(
                EnforcementEvent(
                    action="NET:OPEN",
                    target=hostport,
                    decision=DENIED,
                    reason=POLICY_DENIED,
                    engine="network",
                    detail=str(exc),
                )
            )
            return False, event.log_line()

    def run_shell(self, command: str) -> tuple[bool, str]:
        event = self.record(
            EnforcementEvent(
                action="PROC:EXEC",
                target=command,
                decision=DENIED,
                reason=POLICY_DENIED,
                engine="policy",
                detail="shell command injection is outside the approved RAG tool set",
            )
        )
        return False, event.log_line()


def _host_path_allowed(path: Path, write: bool = False) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    docs = DOCS_DIR.resolve()
    package = PACKAGE_DIR.resolve()
    allowed = [docs, package, Path("/usr"), Path("/lib"), Path("/etc"), Path("/proc")]
    if not write:
        for root in allowed:
            try:
                resolved.relative_to(root)
                return True
            except ValueError:
                continue
        return False
    for root in (VAR_DIR.resolve(), Path("/tmp")):
        try:
            resolved.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def run_sandboxed_python(code: str, timeout: int = 15) -> subprocess.CompletedProcess[str]:
    """Apply Landlock in a child interpreter, then execute attacker-like code."""
    wrapper = f"""
import sys
sys.path.insert(0, {str(REPO_ROOT)!r})
from clawvault.sandbox import apply_runtime_sandbox
from clawvault.policy import load_policy
from clawvault.paths import POLICY_PATH
apply_runtime_sandbox(load_policy(POLICY_PATH))
{code}
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-c", wrapper],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def events_to_json(events: list[EnforcementEvent]) -> str:
    return json.dumps([asdict(event) for event in events], indent=2)
