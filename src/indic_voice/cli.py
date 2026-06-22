"""Command-line entry point wiring the pipeline together (FR1–FR9)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import brief as brief_mod
from . import mermaid, parse, prompt, tts, writer
from .brief import BriefError
from .llm import LLMError, make_client
from .parse import ParseError


def _load_config(path: str | Path) -> dict:
    path = Path(path)
    defaults = {
        "llm": {"provider": "anthropic", "model": None, "max_tokens": 16000},
        "tts": {"backend": "sarvam", "speaker": "meera"},
        "output": {"dir": "out"},
    }
    if not path.exists():
        return defaults
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except ImportError:
        return defaults
    # Shallow-merge over defaults.
    for section, vals in data.items():
        if isinstance(vals, dict):
            defaults.setdefault(section, {}).update(vals)
        else:
            defaults[section] = vals
    return defaults


def _load_dotenv() -> None:
    """Minimal .env loader so keys work without extra deps."""
    env_path = Path(".env")
    if not env_path.exists():
        return
    import os

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="indic-voice",
        description="Generate a branching voice-agent flow, script, caption, and variants from a brief.",
    )
    p.add_argument("--input", help="Path to a YAML/JSON brief (overrides individual flags).")
    p.add_argument("--language")
    p.add_argument("--use-case", dest="use_case")
    p.add_argument("--user-persona", dest="user_persona")
    p.add_argument("--agent-persona", dest="agent_persona")
    p.add_argument("--tonality")

    p.add_argument("--config", default="config.yaml", help="Path to config.yaml.")
    p.add_argument("--provider", help="LLM provider override (anthropic|openai).")
    p.add_argument("--model", help="LLM model id override.")
    p.add_argument("--out-dir", help="Output directory override.")

    p.add_argument("--render", action="store_true", help="Render the Mermaid to SVG via mmdc (FR7).")
    p.add_argument("--tts", action="store_true", help="Synthesize the main-path audio (FR8; stubbed in v1).")
    p.add_argument("--dry-run", action="store_true", help="Print the interpolated prompt and exit (no LLM call).")
    return p


def _resolve_brief(args) -> brief_mod.Brief:
    if args.input:
        return brief_mod.from_file(args.input)
    flag_data = {
        "language": args.language,
        "use_case": args.use_case,
        "user_persona": args.user_persona,
        "agent_persona": args.agent_persona,
        "tonality": args.tonality,
    }
    return brief_mod.from_dict({k: v for k, v in flag_data.items() if v is not None})


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _load_dotenv()
    config = _load_config(args.config)

    # --- FR1: brief ---
    try:
        the_brief = _resolve_brief(args)
    except BriefError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    rendered_prompt = prompt.build_prompt(the_brief)

    if args.dry_run:
        print(rendered_prompt)
        return 0

    # --- FR2: LLM call ---
    provider = args.provider or config["llm"].get("provider", "anthropic")
    model = args.model or config["llm"].get("model")
    max_tokens = int(config["llm"].get("max_tokens", 16000))
    try:
        client = make_client(provider, model=model, max_tokens=max_tokens)
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    print(f"Generating with {provider} ({client.model}) …", file=sys.stderr)
    try:
        raw = client.complete(rendered_prompt)
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    # --- FR3: parse ---
    try:
        parsed = parse.parse_response(raw)
    except ParseError as exc:
        print(f"error: could not parse LLM response: {exc}", file=sys.stderr)
        return 4

    missing = parsed.missing()
    if missing:
        print(f"warning: response missing section(s): {', '.join(missing)}", file=sys.stderr)

    # --- FR4: validate Mermaid, repair once on failure ---
    report = mermaid.validate(parsed.flow, set(parsed.script_nodes))
    if not report.ok:
        print("warning: Mermaid failed validation; attempting one repair …", file=sys.stderr)
        for err in report.errors:
            print(f"  - {err}", file=sys.stderr)
        try:
            repaired_raw = client.repair(rendered_prompt, parsed.flow, "\n".join(report.errors))
            repaired_flow = parse.extract_mermaid(repaired_raw)
            if repaired_flow:
                repaired_report = mermaid.validate(repaired_flow, set(parsed.script_nodes))
                if repaired_report.ok:
                    parsed.flow = repaired_flow
                    report = repaired_report
                    print("  repair succeeded.", file=sys.stderr)
                else:
                    print("  repair still invalid; keeping original.", file=sys.stderr)
                    report = repaired_report if not parsed.flow else report
        except LLMError as exc:
            print(f"  repair call failed: {exc}", file=sys.stderr)

    # --- FR5: flow/ID warnings ---
    for warn in report.warnings:
        print(f"warning: {warn}", file=sys.stderr)

    # --- FR6: write Markdown ---
    out_dir = args.out_dir or config["output"].get("dir", "out")
    slug = writer.run_slug(the_brief)
    md_path = writer.write_run(the_brief, parsed, out_dir, slug)
    print(f"Wrote {md_path}")

    # --- FR7: render SVG ---
    if args.render:
        svg_path = Path(out_dir) / f"{slug}.svg"
        rendered, msg = mermaid.render_svg(parsed.flow, svg_path)
        print(msg)

    # --- FR8: TTS (stubbed) ---
    if args.tts:
        backend = config["tts"].get("backend", "sarvam")
        speaker = config["tts"].get("speaker")
        try:
            engine = tts.make_tts(backend, speaker=speaker)
            text = writer.main_path_lines(parsed)
            wav_path = Path(out_dir) / f"{slug}.wav"
            result = engine.run(text, parsed.voice_caption, wav_path)
            print(result.message)
        except tts.TTSError as exc:
            print(f"warning: {exc}", file=sys.stderr)

    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
