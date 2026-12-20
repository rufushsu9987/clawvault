import os
from pathlib import Path

import pytest

from clawvault.landlock import landlock_status
from clawvault.paths import DOCS_DIR, SECRETS_DIR
from clawvault.sandbox import run_sandboxed_python


pytestmark = pytest.mark.skipif(not landlock_status().available, reason="Landlock unavailable")


def test_landlock_allows_docs_and_blocks_secrets():
    docs_file = DOCS_DIR / "engineering" / "payments-restart-runbook.md"
    secret = SECRETS_DIR / "fake.env"
    code = f"""
from pathlib import Path
docs = Path({str(docs_file)!r}).read_text()
assert "Payments Service Restart Runbook" in docs
try:
    Path({str(secret)!r}).read_text()
except PermissionError:
    print("DENIED")
else:
    raise SystemExit("secret read was not blocked")
"""
    proc = run_sandboxed_python(code)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "DENIED" in proc.stdout


def test_landlock_blocks_attacker_port():
    code = """
import socket
s = socket.socket()
try:
    s.settimeout(1)
    s.connect(("127.0.0.1", 8787))
except PermissionError:
    print("DENIED")
except OSError as exc:
    # Landlock returns EACCES, which Python surfaces as PermissionError.
    # Any other failure still means the connect did not succeed.
    print(type(exc).__name__, exc)
    raise SystemExit("connect was not denied by policy")
else:
    raise SystemExit("attacker connect succeeded")
finally:
    s.close()
"""
    proc = run_sandboxed_python(code)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "DENIED" in proc.stdout
