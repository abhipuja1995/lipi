"""Fail if the committed SKILL.md is out of sync with the template (no drift)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts" / "build_skill.py"
SKILL = ROOT / "plugins" / "indic-voice-flow" / "skills" / "indic-voice-flow" / "SKILL.md"


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_skill", BUILD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_skill_is_freshly_generated():
    builder = _load_builder()
    expected = builder.build()
    actual = SKILL.read_text(encoding="utf-8")
    assert actual == expected, (
        "skill/indic-voice-flow/SKILL.md is stale. "
        "Run: python scripts/build_skill.py"
    )


def test_skill_has_frontmatter_and_body():
    builder = _load_builder()
    content = builder.build()
    assert content.startswith("---\nname: indic-voice-flow")
    assert "## 1. FLOW DIAGRAM" in content
    assert "SELF-VALIDATION" in content
    assert "COHERENCE" in content
