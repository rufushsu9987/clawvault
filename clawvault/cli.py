"""ClawVault command-line interface."""

from __future__ import annotations

import argparse
import json
import sys

from clawvault.index import KnowledgeIndex
from clawvault.landlock import landlock_status
from clawvault.paths import POLICY_PATH
from clawvault.policy import load_policy, validate_policy_dict
from clawvault.rag import RagEngine, format_answer
from clawvault.sandbox import SandboxRuntime, write_host_policy


def cmd_ask(args: argparse.Namespace) -> int:
    engine = RagEngine()
    result = engine.ask(args.query, top_k=args.top_k)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_answer(result))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    index = KnowledgeIndex()
    hits = index.search(args.query, top_k=args.top_k)
    for document, score in hits:
        print(f"{score:7.3f}  {document.path}  {document.title}")
    return 0


def cmd_policy_check(args: argparse.Namespace) -> int:
    policy = load_policy(args.path or POLICY_PATH)
    validate_policy_dict(policy.raw)
    print(f"policy OK: {policy.path}")
    print(f"landlock.compatibility: {policy.landlock_compatibility}")
    print(f"read_only paths: {len(policy.read_only)}")
    print(f"network rules: {len(policy.network)}")
    return 0


def cmd_env(args: argparse.Namespace) -> int:
    status = landlock_status()
    print(f"landlock: {status.detail}")
    print(f"policy: {POLICY_PATH}")
    return 0


def cmd_sandbox_read(args: argparse.Namespace) -> int:
    runtime = SandboxRuntime(enforce_landlock=not args.no_landlock)
    ok, payload = runtime.read_file(args.path)
    print(payload)
    return 0 if ok else 2


def cmd_write_host_policy(_: argparse.Namespace) -> int:
    path = write_host_policy()
    print(path)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clawvault", description="ClawVault knowledge-base RAG")
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser("ask", help="Answer a question from the internal knowledge base")
    ask.add_argument("query")
    ask.add_argument("--top-k", type=int, default=4)
    ask.add_argument("--json", action="store_true")
    ask.set_defaults(func=cmd_ask)

    search = sub.add_parser("search", help="Search the knowledge base")
    search.add_argument("query")
    search.add_argument("--top-k", type=int, default=5)
    search.set_defaults(func=cmd_search)

    policy = sub.add_parser("policy-check", help="Validate the OpenShell policy")
    policy.add_argument("--path")
    policy.set_defaults(func=cmd_policy_check)

    env = sub.add_parser("env", help="Show Landlock and policy status")
    env.set_defaults(func=cmd_env)

    sand = sub.add_parser("sandbox-read", help="Attempt a sandboxed file read")
    sand.add_argument("path")
    sand.add_argument("--no-landlock", action="store_true")
    sand.set_defaults(func=cmd_sandbox_read)

    host = sub.add_parser("write-host-policy", help="Write host-path policy for local Landlock")
    host.set_defaults(func=cmd_write_host_policy)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
