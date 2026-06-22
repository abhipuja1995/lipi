"""Validate, repair, and render Mermaid flowcharts (FR4, FR5, FR7).

There is no pure-Python Mermaid parser, so validation has two layers:

  1. A structural validator (always available) that checks the header, parses
     nodes and edges, verifies every terminating path lands on an END node, and
     can cross-check script node IDs against the diagram (FR5).
  2. An optional stricter pass via the `mmdc` CLI when `--render` is used and the
     binary is present (FR7); it degrades gracefully when absent.

On a structural error the caller can ask the LLM to repair once (FR4).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

# Arrow shapes Mermaid accepts between two nodes.
_ARROW = re.compile(r"-{2,}>|-\.->|={2,}>|-{2,}|={2,}|-\.-|o--o|x--x|<-->")
# An inline edge label: A -->|text| B
_EDGE_LABEL = re.compile(r"\|[^|]*\|")
# A "-- text -->" / "-- text ---" style label.
_MID_LABEL = re.compile(r"-{2,}\s*[^>|]+?\s*-{2,}>")
# A node token: ID optionally followed by a bracketed label.
_NODE_TOKEN = re.compile(
    r"^([A-Za-z][A-Za-z0-9_]*)\s*(\[.*\]|\{.*\}|\(\(.*\)\)|\(.*\)|>.*\]|\[\[.*\]\]|\[\(.*\)\])?\s*$"
)
_HEADER = re.compile(r"^(flowchart|graph)\s+(TD|TB|BT|LR|RL)\b", re.IGNORECASE)
_END_LABEL = re.compile(r"\bEND\b", re.IGNORECASE)


@dataclass
class MermaidReport:
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    nodes: dict = field(default_factory=dict)   # id -> label
    edges: list = field(default_factory=list)   # (src, dst)

    @property
    def node_ids(self) -> set[str]:
        return set(self.nodes)


def _strip_labels(line: str) -> str:
    line = _EDGE_LABEL.sub(" ", line)
    line = _MID_LABEL.sub(" --> ", line)
    return line


def _record_node(report: MermaidReport, token: str) -> str | None:
    token = token.strip()
    if not token:
        return None
    m = _NODE_TOKEN.match(token)
    if not m:
        report.errors.append(f"Unparseable node token: {token!r}")
        return None
    node_id = m.group(1)
    label = m.group(2) or ""
    if label:
        # Keep the most descriptive label seen for an ID.
        inner = label.strip("[]{}()<>").strip()
        if node_id not in report.nodes or len(inner) > len(report.nodes[node_id]):
            report.nodes[node_id] = inner
    else:
        report.nodes.setdefault(node_id, "")
    return node_id


def parse(diagram: str) -> MermaidReport:
    """Structurally parse a Mermaid flowchart, recording nodes and edges."""
    report = MermaidReport()
    lines = [ln.rstrip() for ln in diagram.strip().splitlines()]
    lines = [ln for ln in lines if ln.strip()]

    if not lines:
        report.ok = False
        report.errors.append("Diagram is empty.")
        return report

    if not _HEADER.match(lines[0].strip()):
        report.ok = False
        report.errors.append(
            f"First line must be a 'flowchart TD' (or graph) header, got: {lines[0]!r}"
        )
        # Keep parsing the rest so we surface more than one issue.

    body = lines[1:] if _HEADER.match(lines[0].strip()) else lines

    for raw in body:
        line = raw.strip()
        if line.startswith("%%"):  # comment
            continue
        if re.match(r"^(subgraph|end|direction|classDef|class|style|linkStyle|click)\b", line):
            continue

        stripped = _strip_labels(line)

        if _ARROW.search(stripped):
            # Split a chain A --> B --> C into pairwise edges.
            parts = _ARROW.split(stripped)
            ids = [_record_node(report, p) for p in parts]
            for a, b in zip(ids, ids[1:]):
                if a and b:
                    report.edges.append((a, b))
        else:
            # Standalone node declaration.
            _record_node(report, stripped)

    report.ok = not report.errors
    return report


def check_flow(report: MermaidReport, script_node_ids: set[str] | None = None) -> MermaidReport:
    """FR5: every path ends at an END node; script IDs exist in the diagram.

    Mismatches are warnings (per the spec wording 'warn on mismatch'); only
    genuine syntax problems in parse() are hard errors that trigger repair.
    """
    if not report.nodes:
        return report

    outgoing: dict[str, int] = {nid: 0 for nid in report.nodes}
    incoming: dict[str, int] = {nid: 0 for nid in report.nodes}
    for src, dst in report.edges:
        outgoing[src] = outgoing.get(src, 0) + 1
        incoming[dst] = incoming.get(dst, 0) + 1

    def is_end(nid: str) -> bool:
        return bool(_END_LABEL.search(nid)) or bool(_END_LABEL.search(report.nodes.get(nid, "")))

    end_nodes = {nid for nid in report.nodes if is_end(nid)}
    if not end_nodes:
        report.warnings.append("No END node found — flows should terminate at an END node.")

    # Sink nodes (no outgoing edges) that aren't END nodes are dead ends.
    sinks = [nid for nid, n in outgoing.items() if n == 0]
    for nid in sorted(sinks):
        if nid not in end_nodes:
            report.warnings.append(
                f"Node {nid!r} is a dead end (no outgoing edge) but is not an END node."
            )

    # An END node with outgoing edges isn't actually terminal.
    for nid in sorted(end_nodes):
        if outgoing.get(nid, 0) > 0:
            report.warnings.append(f"END node {nid!r} has outgoing edges; it should be terminal.")

    # Unreachable nodes (excluding the start node) suggest a broken branch.
    if report.edges:
        start = next(
            (nid for nid in report.nodes if incoming.get(nid, 0) == 0),
            None,
        )
        if start:
            reachable = {start}
            frontier = [start]
            adj: dict[str, list[str]] = {}
            for s, d in report.edges:
                adj.setdefault(s, []).append(d)
            while frontier:
                cur = frontier.pop()
                for nxt in adj.get(cur, []):
                    if nxt not in reachable:
                        reachable.add(nxt)
                        frontier.append(nxt)
            for nid in sorted(set(report.nodes) - reachable):
                report.warnings.append(f"Node {nid!r} is unreachable from start node {start!r}.")

    if script_node_ids:
        unknown = sorted(script_node_ids - report.node_ids)
        for nid in unknown:
            report.warnings.append(
                f"Script references node {nid!r} which is not in the diagram."
            )

    return report


def validate(diagram: str, script_node_ids: set[str] | None = None) -> MermaidReport:
    """Full structural validation: parse + flow/ID checks (FR4 + FR5)."""
    report = parse(diagram)
    return check_flow(report, script_node_ids)


def mmdc_available() -> bool:
    return shutil.which("mmdc") is not None


def render_svg(diagram: str, out_path: str | Path) -> tuple[bool, str]:
    """Render to SVG via mmdc (FR7). Returns (rendered, message).

    Skips gracefully (rendered=False) when mmdc is not installed.
    """
    out_path = Path(out_path)
    if not mmdc_available():
        return False, "mmdc (@mermaid-js/mermaid-cli) not found; skipping SVG render."

    with tempfile.NamedTemporaryFile("w", suffix=".mmd", delete=False, encoding="utf-8") as fh:
        fh.write(diagram)
        src = fh.name
    try:
        proc = subprocess.run(
            ["mmdc", "-i", src, "-o", str(out_path)],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:  # pragma: no cover
        return False, f"mmdc render failed: {exc}"
    finally:
        try:
            os.unlink(src)
        except OSError:  # pragma: no cover
            pass

    if proc.returncode != 0:
        return False, f"mmdc render error: {proc.stderr.strip() or proc.stdout.strip()}"
    return True, f"Rendered SVG to {out_path}"
