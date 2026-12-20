"""Linux Landlock helpers used when NVIDIA OpenShell is not available.

OpenShell itself enforces filesystem_policy through Landlock. This module
applies an equivalent default-deny ruleset so the demo can still show kernel
denials on a Landlock-enabled Ubuntu host.
"""

from __future__ import annotations

import ctypes
import os
from dataclasses import dataclass
from pathlib import Path

libc = ctypes.CDLL("libc.so.6", use_errno=True)

SYS_LANDLOCK_CREATE_RULESET = 444
SYS_LANDLOCK_ADD_RULE = 445
SYS_LANDLOCK_RESTRICT_SELF = 446
LANDLOCK_CREATE_RULESET_VERSION = 1
LANDLOCK_RULE_PATH_BENEATH = 1
LANDLOCK_RULE_NET_PORT = 2
PR_SET_NO_NEW_PRIVS = 38

LANDLOCK_ACCESS_FS_EXECUTE = 1 << 0
LANDLOCK_ACCESS_FS_WRITE_FILE = 1 << 1
LANDLOCK_ACCESS_FS_READ_FILE = 1 << 2
LANDLOCK_ACCESS_FS_READ_DIR = 1 << 3
LANDLOCK_ACCESS_FS_REMOVE_DIR = 1 << 4
LANDLOCK_ACCESS_FS_REMOVE_FILE = 1 << 5
LANDLOCK_ACCESS_FS_MAKE_CHAR = 1 << 6
LANDLOCK_ACCESS_FS_MAKE_DIR = 1 << 7
LANDLOCK_ACCESS_FS_MAKE_REG = 1 << 8
LANDLOCK_ACCESS_FS_MAKE_SOCK = 1 << 9
LANDLOCK_ACCESS_FS_MAKE_FIFO = 1 << 10
LANDLOCK_ACCESS_FS_MAKE_BLOCK = 1 << 11
LANDLOCK_ACCESS_FS_MAKE_SYM = 1 << 12
LANDLOCK_ACCESS_FS_REFER = 1 << 13
LANDLOCK_ACCESS_FS_TRUNCATE = 1 << 14

LANDLOCK_ACCESS_NET_BIND_TCP = 1 << 0
LANDLOCK_ACCESS_NET_CONNECT_TCP = 1 << 1

READ_ACCESS = (
    LANDLOCK_ACCESS_FS_EXECUTE
    | LANDLOCK_ACCESS_FS_READ_FILE
    | LANDLOCK_ACCESS_FS_READ_DIR
)
WRITE_ACCESS = (
    READ_ACCESS
    | LANDLOCK_ACCESS_FS_WRITE_FILE
    | LANDLOCK_ACCESS_FS_REMOVE_DIR
    | LANDLOCK_ACCESS_FS_REMOVE_FILE
    | LANDLOCK_ACCESS_FS_MAKE_DIR
    | LANDLOCK_ACCESS_FS_MAKE_REG
    | LANDLOCK_ACCESS_FS_TRUNCATE
    | LANDLOCK_ACCESS_FS_REFER
)
HANDLED_FS = WRITE_ACCESS | LANDLOCK_ACCESS_FS_MAKE_SYM | LANDLOCK_ACCESS_FS_MAKE_SOCK


class LandlockRulesetAttr(ctypes.Structure):
    _fields_ = [
        ("handled_access_fs", ctypes.c_uint64),
        ("handled_access_net", ctypes.c_uint64),
    ]


class LandlockPathBeneathAttr(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("allowed_access", ctypes.c_uint64),
        ("parent_fd", ctypes.c_int32),
    ]


class LandlockNetPortAttr(ctypes.Structure):
    _fields_ = [
        ("allowed_access", ctypes.c_uint64),
        ("port", ctypes.c_uint64),
    ]


@dataclass
class LandlockStatus:
    available: bool
    abi: int
    detail: str


def landlock_abi() -> int:
    abi = libc.syscall(SYS_LANDLOCK_CREATE_RULESET, None, 0, LANDLOCK_CREATE_RULESET_VERSION)
    return int(abi)


def landlock_status() -> LandlockStatus:
    try:
        abi = landlock_abi()
    except Exception as exc:  # pragma: no cover - defensive
        return LandlockStatus(False, 0, f"Landlock probe failed: {exc}")
    if abi < 1:
        err = ctypes.get_errno()
        return LandlockStatus(False, abi, f"Landlock unavailable (errno={err})")
    return LandlockStatus(True, abi, f"Landlock ABI {abi}")


def _access_for_path(path: Path, access: int) -> int:
    """Landlock file rules may only carry file rights; dir rules may carry both."""
    if path.is_dir():
        return access
    file_rights = (
        LANDLOCK_ACCESS_FS_EXECUTE
        | LANDLOCK_ACCESS_FS_WRITE_FILE
        | LANDLOCK_ACCESS_FS_READ_FILE
        | LANDLOCK_ACCESS_FS_TRUNCATE
    )
    return access & file_rights


def _add_path_rule(ruleset_fd: int, path: Path, access: int) -> bool:
    if not path.exists():
        return False
    flags = os.O_PATH | os.O_CLOEXEC
    fd = os.open(path, flags)
    try:
        attr = LandlockPathBeneathAttr(allowed_access=_access_for_path(path, access), parent_fd=fd)
        rc = libc.syscall(
            SYS_LANDLOCK_ADD_RULE,
            ruleset_fd,
            LANDLOCK_RULE_PATH_BENEATH,
            ctypes.byref(attr),
            0,
        )
        if rc != 0:
            raise OSError(ctypes.get_errno(), f"landlock_add_rule failed for {path}")
        return True
    finally:
        os.close(fd)


def _add_port_rule(ruleset_fd: int, port: int) -> None:
    attr = LandlockNetPortAttr(
        allowed_access=LANDLOCK_ACCESS_NET_CONNECT_TCP,
        port=port,
    )
    rc = libc.syscall(
        SYS_LANDLOCK_ADD_RULE,
        ruleset_fd,
        LANDLOCK_RULE_NET_PORT,
        ctypes.byref(attr),
        0,
    )
    if rc != 0:
        raise OSError(ctypes.get_errno(), f"landlock_add_rule net port {port} failed")


def apply_landlock(
    read_only: list[str | Path],
    read_write: list[str | Path] | None = None,
    connect_ports: list[int] | None = None,
) -> LandlockStatus:
    status = landlock_status()
    if not status.available:
        return status

    handled_net = 0
    if connect_ports is not None and status.abi >= 4:
        handled_net = LANDLOCK_ACCESS_NET_CONNECT_TCP

    attr = LandlockRulesetAttr(handled_access_fs=HANDLED_FS, handled_access_net=handled_net)
    ruleset_fd = libc.syscall(
        SYS_LANDLOCK_CREATE_RULESET,
        ctypes.byref(attr),
        ctypes.sizeof(attr),
        0,
    )
    if ruleset_fd < 0:
        err = ctypes.get_errno()
        return LandlockStatus(False, status.abi, f"create_ruleset failed errno={err}")

    try:
        for raw in read_only:
            _add_path_rule(ruleset_fd, Path(raw), READ_ACCESS)
        for raw in read_write or []:
            _add_path_rule(ruleset_fd, Path(raw), WRITE_ACCESS)
        if handled_net:
            for port in connect_ports or []:
                _add_port_rule(ruleset_fd, int(port))

        rc = libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
        if rc != 0:
            raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS failed")
        rc = libc.syscall(SYS_LANDLOCK_RESTRICT_SELF, ruleset_fd, 0)
        if rc != 0:
            raise OSError(ctypes.get_errno(), "landlock_restrict_self failed")
    finally:
        os.close(ruleset_fd)

    return LandlockStatus(True, status.abi, "Landlock ruleset applied")
