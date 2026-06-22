"""Write the single Markdown run file and derive output paths (FR6)."""

from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

from .brief import Brief
from .parse import ParsedResponse


def run_slug(brief: Brief, when: _dt.datetime | None = None) -> str:
    when = when or _dt.datetime.now()
    stamp = when.strftime("%Y%m%d-%H%M%S")
    uc = re.sub(r"[^a-z0-9]+", "-", brief.use_case.lower()).strip("-")[:40] or "run"
    return f"{stamp}-{uc}"


def main_path_lines(parsed: ParsedResponse) -> str:
    """Best-effort main path: ordered script node lines (FR8 input).

    Without re-walking the graph we use document order of script nodes, which
    follows the conversational happy path the model writes top-to-bottom.
    """
    return "\n".join(parsed.script_nodes.values()).strip()


def build_markdown(brief: Brief, parsed: ParsedResponse) -> str:
    b = brief.as_dict()
    flow = parsed.flow.strip()
    lines = [
        f"# Voice script — {brief.use_case}",
        "",
        "## Brief",
        "",
        f"- **Language:** {b['language']}",
        f"- **Use case:** {b['use_case']}",
        f"- **User persona:** {b['user_persona']}",
        f"- **Agent persona:** {b['agent_persona']}",
        f"- **Tonality:** {b['tonality']}",
        "",
        "## 1. Flow diagram",
        "",
        "```mermaid",
        flow,
        "```",
        "",
        "## 2. Script",
        "",
        parsed.script.strip() or "_(none)_",
        "",
        "## 3. Voice caption",
        "",
        parsed.voice_caption.strip() or "_(none)_",
        "",
        "## 4. Tonality variants",
        "",
        parsed.variants.strip() or "_(none)_",
        "",
    ]
    return "\n".join(lines)


def write_run(
    brief: Brief,
    parsed: ParsedResponse,
    out_dir: str | Path,
    slug: str,
) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"{slug}.md"
    md_path.write_text(build_markdown(brief, parsed), encoding="utf-8")
    return md_path
