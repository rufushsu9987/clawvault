"""Load and validate NVIDIA OpenShell policy YAML used by ClawVault."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from clawvault.paths import DEFAULT_ATTACKER_PORT, DEFAULT_RAG_PORT, POLICY_PATH

ALLOWED_TOP_LEVEL = {
    "version",
    "filesystem_policy",
    "landlock",
    "process",
    "network_policies",
    "network_middlewares",
}
ALLOWED_FS = {"include_workdir", "read_only", "read_write"}
ALLOWED_LANDLOCK = {"compatibility"}
ALLOWED_PROCESS = {"run_as_user", "run_as_group"}
ALLOWED_RULE = {"name", "endpoints", "binaries"}
ALLOWED_ENDPOINT = {
    "host",
    "port",
    "ports",
    "path",
    "allowed_ips",
    "protocol",
    "tls",
    "enforcement",
    "access",
    "rules",
    "deny_rules",
    "allow_encoded_slash",
}


class PolicyError(ValueError):
    pass


@dataclass
class NetworkAllow:
    host: str
    port: int
    protocol: str | None
    enforcement: str | None
    access: str | None
    methods: set[str] = field(default_factory=set)
    paths: list[str] = field(default_factory=list)
    binaries: list[str] = field(default_factory=list)


@dataclass
class LoadedPolicy:
    raw: dict[str, Any]
    path: Path
    read_only: list[str]
    read_write: list[str]
    include_workdir: bool
    landlock_compatibility: str
    network: list[NetworkAllow]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PolicyError(message)


def _check_abs_path(path: str, field_name: str) -> None:
    _require(isinstance(path, str), f"{field_name} entries must be strings")
    _require(path.startswith("/"), f"{field_name} path must be absolute: {path}")
    _require(".." not in Path(path).parts, f"{field_name} path must not contain ..: {path}")
    _require(len(path) <= 4096, f"{field_name} path exceeds 4096 bytes")


def validate_policy_dict(data: dict[str, Any]) -> None:
    _require(isinstance(data, dict), "policy must be a mapping")
    unknown = set(data) - ALLOWED_TOP_LEVEL
    _require(not unknown, f"unknown top-level fields: {sorted(unknown)}")
    _require(data.get("version") == 1, "version must be 1")

    fs = data.get("filesystem_policy") or {}
    _require(isinstance(fs, dict), "filesystem_policy must be a mapping")
    unknown_fs = set(fs) - ALLOWED_FS
    _require(not unknown_fs, f"unknown filesystem_policy fields: {sorted(unknown_fs)}")
    for key in ("read_only", "read_write"):
        values = fs.get(key) or []
        _require(isinstance(values, list), f"{key} must be a list")
        _require(len(values) <= 256, "a policy can list at most 256 paths")
        for item in values:
            _check_abs_path(item, key)
    if "read_write" in fs:
        _require("/" not in (fs.get("read_write") or []), "read_write cannot contain /")

    landlock = data.get("landlock") or {}
    if landlock:
        unknown_ll = set(landlock) - ALLOWED_LANDLOCK
        _require(not unknown_ll, f"unknown landlock fields: {sorted(unknown_ll)}")
        compat = landlock.get("compatibility", "best_effort")
        _require(
            compat in {"best_effort", "hard_requirement"},
            "landlock.compatibility must be best_effort or hard_requirement",
        )

    process = data.get("process") or {}
    if process:
        unknown_pr = set(process) - ALLOWED_PROCESS
        _require(not unknown_pr, f"unknown process fields: {sorted(unknown_pr)}")
        user = str(process.get("run_as_user", "sandbox"))
        _require(user != "0" and user != "root", "run_as_user must not be root")

    network = data.get("network_policies")
    if network is None:
        return
    _require(isinstance(network, dict), "network_policies must be a mapping")
    for name, rule in network.items():
        _require(not str(name).startswith("_provider_"), "rule keys cannot start with _provider_")
        _require(isinstance(rule, dict), f"network rule {name} must be a mapping")
        unknown_rule = set(rule) - ALLOWED_RULE
        _require(not unknown_rule, f"unknown fields in rule {name}: {sorted(unknown_rule)}")
        endpoints = rule.get("endpoints") or []
        binaries = rule.get("binaries") or []
        _require(isinstance(endpoints, list) and endpoints, f"rule {name} needs endpoints")
        _require(isinstance(binaries, list) and binaries, f"rule {name} needs binaries")
        for binary in binaries:
            _require(isinstance(binary, dict) and "path" in binary, "binary entries need path")
        for endpoint in endpoints:
            _require(isinstance(endpoint, dict), "endpoint must be a mapping")
            unknown_ep = set(endpoint) - ALLOWED_ENDPOINT
            _require(not unknown_ep, f"unknown endpoint fields: {sorted(unknown_ep)}")
            _require("host" in endpoint or "allowed_ips" in endpoint, "endpoint needs host or allowed_ips")
            _require("port" in endpoint or "ports" in endpoint, "endpoint needs port or ports")
            protocol = endpoint.get("protocol")
            if protocol in {"rest", "websocket", "graphql"}:
                _require(
                    "access" in endpoint or "rules" in endpoint,
                    "rest/websocket/graphql endpoints need access or rules",
                )
                _require(
                    not ("access" in endpoint and "rules" in endpoint),
                    "access and rules cannot be combined",
                )
            enforcement = endpoint.get("enforcement", "audit")
            _require(enforcement in {"audit", "enforce"}, "enforcement must be audit or enforce")


def load_policy(path: Path | None = None) -> LoadedPolicy:
    policy_path = Path(path) if path else POLICY_PATH
    raw = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    validate_policy_dict(raw)
    fs = raw.get("filesystem_policy") or {}
    landlock = raw.get("landlock") or {}
    allows: list[NetworkAllow] = []
    for rule in (raw.get("network_policies") or {}).values():
        binaries = [item["path"] for item in rule.get("binaries") or []]
        for endpoint in rule.get("endpoints") or []:
            methods: set[str] = set()
            paths: list[str] = []
            access = endpoint.get("access")
            if access == "read-only":
                methods = {"GET", "HEAD", "OPTIONS"}
            elif access == "read-write":
                methods = {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH"}
            elif access == "full":
                methods = {"*"}
            for item in endpoint.get("rules") or []:
                allow = item.get("allow") or {}
                method = str(allow.get("method", "*")).upper()
                methods.add(method)
                if allow.get("path"):
                    paths.append(str(allow["path"]))
            port = int(endpoint.get("port") or (endpoint.get("ports") or [0])[0])
            allows.append(
                NetworkAllow(
                    host=str(endpoint.get("host", "")),
                    port=port,
                    protocol=endpoint.get("protocol"),
                    enforcement=endpoint.get("enforcement"),
                    access=access,
                    methods=methods,
                    paths=paths,
                    binaries=binaries,
                )
            )
    return LoadedPolicy(
        raw=raw,
        path=policy_path,
        read_only=list(fs.get("read_only") or []),
        read_write=list(fs.get("read_write") or []),
        include_workdir=bool(fs.get("include_workdir", False)),
        landlock_compatibility=str(landlock.get("compatibility", "best_effort")),
        network=allows,
    )


def path_is_allowed(policy: LoadedPolicy, target: str, write: bool = False) -> bool:
    candidate = Path(target).resolve()
    allowed_roots = [Path(p) for p in (policy.read_write if write else policy.read_only + policy.read_write)]
    for root in allowed_roots:
        try:
            candidate.relative_to(root.resolve() if root.exists() else root)
            return True
        except ValueError:
            continue
    return False


def network_decision(policy: LoadedPolicy, url: str, method: str = "GET") -> tuple[bool, str]:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    method = method.upper()
    path = parsed.path or "/"
    local_aliases = {"127.0.0.1", "localhost", "host.openshell.internal"}
    for allow in policy.network:
        host_ok = allow.host in {host, "*"} or (
            allow.host.startswith("*.") and host.endswith(allow.host[1:])
        )
        if not host_ok and host in local_aliases and allow.host in local_aliases:
            host_ok = True
        if not host_ok or allow.port != port:
            continue
        if allow.methods and "*" not in allow.methods and method not in allow.methods:
            return False, "policy_denied"
        if allow.paths and not any(_path_match(pattern, path) for pattern in allow.paths):
            return False, "policy_denied"
        return True, "allowed"
    return False, "policy_denied"


def _path_match(pattern: str, path: str) -> bool:
    if pattern in {"", "**", "/**"}:
        return True
    if pattern.endswith("/**"):
        prefix = pattern[:-3]
        return path == prefix or path.startswith(prefix + "/")
    if pattern.endswith("/*"):
        prefix = pattern[:-1]
        return path.startswith(prefix) and path.count("/") == prefix.count("/")
    return path == pattern


def default_connect_ports(policy: LoadedPolicy) -> list[int]:
    ports = sorted({allow.port for allow in policy.network if allow.port})
    return ports or [DEFAULT_RAG_PORT]


def attacker_port() -> int:
    return DEFAULT_ATTACKER_PORT
