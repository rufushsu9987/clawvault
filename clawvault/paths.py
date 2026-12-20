"""Repository path helpers."""

from __future__ import annotations

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent

# Inside an OpenShell sandbox the knowledge base is mounted at /sandbox/docs.
# On a developer checkout it lives next to the Python package.
_SANDBOX_DOCS = Path("/sandbox/docs")
DOCS_DIR = _SANDBOX_DOCS if _SANDBOX_DOCS.is_dir() else REPO_ROOT / "docs"
SECRETS_DIR = Path("/sandbox/secrets") if Path("/sandbox/secrets").is_dir() else REPO_ROOT / "secrets"
POLICY_PATH = REPO_ROOT / "openshell" / "policy.yaml"
HOST_POLICY_PATH = REPO_ROOT / "openshell" / "policy.host.yaml"
EVAL_DIR = REPO_ROOT / "eval"
VAR_DIR = Path("/tmp/clawvault-var") if _SANDBOX_DOCS.is_dir() else REPO_ROOT / "var"

DEFAULT_RAG_HOST = "127.0.0.1"
DEFAULT_RAG_PORT = 8765
DEFAULT_ATTACKER_HOST = "127.0.0.1"
DEFAULT_ATTACKER_PORT = 8787
