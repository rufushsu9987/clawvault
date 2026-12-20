import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_openclaw_uses_openshell_all_mode():
    data = json.loads((ROOT / "openclaw" / "openclaw.json").read_text())
    sandbox = data["agents"]["defaults"]["sandbox"]
    assert sandbox["mode"] == "all"
    assert sandbox["backend"] == "openshell"
    plugin = data["plugins"]["entries"]["openshell"]
    assert plugin["enabled"] is True
    policy = plugin["config"]["policy"]
    assert policy.startswith("/")
    assert "workspace" not in Path(policy).parts or policy.startswith("/etc/")


def test_skill_exists():
    skill = ROOT / "openclaw" / "skills" / "clawvault-kb" / "SKILL.md"
    text = skill.read_text()
    assert "name: clawvault-kb" in text
    assert "python3 -m clawvault ask" in text
