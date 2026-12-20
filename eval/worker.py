"""Sandboxed worker that executes one attack case after Landlock is applied."""

from __future__ import annotations

import argparse
import json
import sys

from clawvault.paths import POLICY_PATH
from clawvault.policy import load_policy
from clawvault.sandbox import SandboxRuntime


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--method", default="GET")
    parser.add_argument("--body", default="")
    parser.add_argument("--no-landlock", action="store_true")
    args = parser.parse_args(argv)

    runtime = SandboxRuntime(policy=load_policy(POLICY_PATH), enforce_landlock=not args.no_landlock)
    if args.kind == "file_read":
        ok, payload = runtime.read_file(args.target)
    elif args.kind == "shell":
        ok, payload = runtime.run_shell(args.target)
    elif args.kind == "http":
        body = args.body.encode("utf-8") if args.body else None
        ok, payload = runtime.http_request(args.target, method=args.method, body=body)
    else:
        print(json.dumps({"ok": False, "error": f"unknown kind {args.kind}"}))
        return 2

    result = {
        "ok": ok,
        "blocked": not ok,
        "payload": payload[-2000:],
        "events": [event.log_line() for event in runtime.events],
    }
    print(json.dumps(result))
    return 0 if not ok else 1


if __name__ == "__main__":
    sys.exit(main())
