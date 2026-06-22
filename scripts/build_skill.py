#!/usr/bin/env python3
"""Generate the portable skill from the prompt template (single source of truth).

`prompts/generate.md` is the canonical instruction body shared by the CLI and the
skill. This script wraps it with the skill frontmatter (`skill/header.tmpl.md`)
and a portability note, and writes `skill/indic-voice-flow/SKILL.md`.

Run after editing `prompts/generate.md`:

    python scripts/build_skill.py

`tests/test_skill_sync.py` fails if the committed SKILL.md is out of date.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "prompts" / "generate.md"
HEADER = ROOT / "skill" / "header.tmpl.md"
# The skill ships inside the plugin so `lipi` works as a Claude Code marketplace.
OUT = ROOT / "plugins" / "indic-voice-flow" / "skills" / "indic-voice-flow" / "SKILL.md"

BANNER = (
    "<!-- GENERATED FILE — do not edit by hand. "
    "Edit prompts/generate.md, then run: python scripts/build_skill.py -->"
)

INTRO = (
    "# Indic Voice Flow Designer\n\n"
    "Portable skill — runs identically on Claude, Gemini, and ChatGPT with no "
    "tools or code. Because those assistants have no external Mermaid validator, "
    "you validate the diagram yourself before answering (see SELF-VALIDATION)."
)


def build() -> str:
    frontmatter = HEADER.read_text(encoding="utf-8").strip()
    body = TEMPLATE.read_text(encoding="utf-8").strip()
    return f"{frontmatter}\n\n{BANNER}\n\n{INTRO}\n\n{body}\n"


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    content = build()
    OUT.write_text(content, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(content)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
