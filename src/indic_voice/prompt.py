"""Interpolate the Appendix A prompt template with a brief (FR2)."""

from __future__ import annotations

import re
from pathlib import Path

from .brief import Brief

DEFAULT_TEMPLATE = Path(__file__).resolve().parents[2] / "prompts" / "generate.md"

_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")


def load_template(path: str | Path | None = None) -> str:
    path = Path(path) if path else DEFAULT_TEMPLATE
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8")


def build_prompt(brief: Brief, template: str | None = None) -> str:
    """Substitute {{field}} placeholders with brief values.

    Unknown placeholders are left intact rather than silently dropped, so a
    malformed template surfaces visibly in the rendered prompt.
    """
    tmpl = template if template is not None else load_template()
    values = brief.as_dict()

    def _sub(match: re.Match) -> str:
        key = match.group(1)
        return str(values.get(key, match.group(0)))

    return _PLACEHOLDER.sub(_sub, tmpl)
