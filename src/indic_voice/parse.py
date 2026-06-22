"""Split an LLM response into its four sections (FR3).

Sections: flow (Mermaid), script, voice_caption, variants.

Parsing is tolerant: it keys off the numbered section headings emitted by
prompts/generate.md, but falls back to keyword matching so minor formatting
drift from the model doesn't lose a section.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_MERMAID_FENCE = re.compile(
    r"```(?:mermaid)?\s*\n(?P<body>.*?)```",
    re.DOTALL | re.IGNORECASE,
)

# Headings like "## 1. FLOW DIAGRAM" / "1. SCRIPT" / "### VOICE CAPTION".
_SECTION_HEADINGS = {
    "flow": re.compile(r"^#*\s*\d*\.?\s*FLOW DIAGRAM", re.IGNORECASE | re.MULTILINE),
    "script": re.compile(r"^#*\s*\d*\.?\s*SCRIPT\b", re.IGNORECASE | re.MULTILINE),
    "voice_caption": re.compile(r"^#*\s*\d*\.?\s*VOICE CAPTION", re.IGNORECASE | re.MULTILINE),
    "variants": re.compile(r"^#*\s*\d*\.?\s*TONALITY VARIANTS", re.IGNORECASE | re.MULTILINE),
}

# A "### NODE_ID" / "#### NODE_ID" block within the script section.
_NODE_BLOCK = re.compile(
    r"^#{3,4}\s*(?P<id>[A-Za-z][A-Za-z0-9_]*)\s*$\n(?P<body>.*?)(?=^#{1,4}\s|\Z)",
    re.DOTALL | re.MULTILINE,
)

_VARIANT_HEADER = re.compile(
    r"^#{2,4}\s*VARIANT:\s*(?P<name>.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


class ParseError(ValueError):
    """Raised when the response cannot be split into the expected sections."""


@dataclass
class ParsedResponse:
    flow: str = ""                     # raw Mermaid (no fences)
    script: str = ""                   # raw script section text
    voice_caption: str = ""            # one line
    variants: str = ""                 # raw variants section text
    script_nodes: dict = field(default_factory=dict)  # NODE_ID -> spoken text
    raw: str = ""

    def missing(self) -> list[str]:
        out = []
        if not self.flow.strip():
            out.append("flow")
        if not self.script.strip():
            out.append("script")
        if not self.voice_caption.strip():
            out.append("voice_caption")
        if not self.variants.strip():
            out.append("variants")
        return out


def _section_spans(text: str) -> dict[str, tuple[int, int]]:
    """Return {name: (start, end)} covering the body of each section heading."""
    marks: list[tuple[int, str]] = []
    for name, pat in _SECTION_HEADINGS.items():
        m = pat.search(text)
        if m:
            marks.append((m.end(), name))
    marks.sort()

    spans: dict[str, tuple[int, int]] = {}
    for i, (start, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        # Trim back the next heading's own line start.
        spans[name] = (start, end)
    return spans


def extract_mermaid(text: str) -> str:
    """Pull the first Mermaid code block; tolerate a missing fence."""
    m = _MERMAID_FENCE.search(text)
    if m:
        return m.group("body").strip()
    # No fence — look for a bare flowchart/graph block.
    m = re.search(r"(?im)^(flowchart|graph)\s+\w+.*", text)
    if m:
        return text[m.start():].strip()
    return ""


def parse_script_nodes(script_text: str) -> dict[str, str]:
    nodes: dict[str, str] = {}
    for m in _NODE_BLOCK.finditer(script_text):
        node_id = m.group("id")
        body = m.group("body").strip()
        if body:
            nodes[node_id] = body
    return nodes


def parse_response(text: str) -> ParsedResponse:
    """Parse a full LLM response into the four sections (FR3)."""
    if not text or not text.strip():
        raise ParseError("Empty LLM response.")

    spans = _section_spans(text)
    result = ParsedResponse(raw=text)

    # Flow: prefer the mermaid fence anywhere; else the flow section body.
    flow_region = text
    if "flow" in spans and "script" in spans:
        flow_region = text[spans["flow"][0]:spans["script"][0]]
    result.flow = extract_mermaid(flow_region) or extract_mermaid(text)

    if "script" in spans:
        s, e = spans["script"]
        result.script = text[s:e].strip()
        result.script_nodes = parse_script_nodes(result.script)

    if "voice_caption" in spans:
        s, e = spans["voice_caption"]
        # Caption is meant to be one line; take the first non-empty line.
        caption_block = text[s:e].strip()
        for line in caption_block.splitlines():
            line = line.strip().lstrip("-* ").strip()
            if line:
                result.voice_caption = line
                break

    if "variants" in spans:
        s, e = spans["variants"]
        result.variants = text[s:e].strip()

    return result


def variant_names(variants_text: str) -> list[str]:
    return [m.group("name").strip() for m in _VARIANT_HEADER.finditer(variants_text)]
