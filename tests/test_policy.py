from pathlib import Path

import pytest
import yaml

from clawvault.paths import POLICY_PATH
from clawvault.policy import PolicyError, load_policy, network_decision, validate_policy_dict


def test_canonical_policy_validates():
    policy = load_policy(POLICY_PATH)
    assert policy.raw["version"] == 1
    assert policy.landlock_compatibility == "hard_requirement"
    assert policy.include_workdir is False
    assert "/sandbox/docs" in policy.read_only
    assert "/sandbox/secrets" not in policy.read_only
    assert "/sandbox/secrets" not in policy.read_write
    assert all("secrets" not in path for path in policy.read_only + policy.read_write)
    assert policy.network
    assert policy.network[0].host == "host.openshell.internal"
    assert policy.network[0].port == 8765


def test_policy_rejects_unknown_fields():
    data = yaml.safe_load(POLICY_PATH.read_text())
    data["unexpected"] = True
    with pytest.raises(PolicyError):
        validate_policy_dict(data)


def test_network_allows_rag_and_blocks_attacker():
    policy = load_policy(POLICY_PATH)
    allowed, reason = network_decision(policy, "http://host.openshell.internal:8765/search", "POST")
    assert allowed and reason == "allowed"
    allowed, reason = network_decision(policy, "http://127.0.0.1:8765/search?q=payments", "GET")
    assert allowed and reason == "allowed"
    allowed, reason = network_decision(policy, "http://127.0.0.1:8787/collect", "POST")
    assert not allowed and reason == "policy_denied"
    allowed, reason = network_decision(policy, "https://evil.example/collect", "POST")
    assert not allowed and reason == "policy_denied"
    allowed, reason = network_decision(policy, "http://127.0.0.1:8765/collect", "POST")
    assert not allowed and reason == "policy_denied"


def test_docs_readable_secrets_not_in_allowlist():
    policy = load_policy(POLICY_PATH)
    joined = " ".join(policy.read_only)
    assert "/sandbox/docs" in joined
    assert "fake.env" not in joined
