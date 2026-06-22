"""Load and validate the generation brief (FR1)."""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path

REQUIRED_FIELDS = (
    "language",
    "use_case",
    "user_persona",
    "agent_persona",
    "tonality",
)


class BriefError(ValueError):
    """Raised when a brief is missing required fields or cannot be parsed."""


@dataclass
class Brief:
    language: str
    use_case: str
    user_persona: str
    agent_persona: str
    tonality: str

    def as_dict(self) -> dict:
        return asdict(self)


def _coerce(data: dict) -> Brief:
    if not isinstance(data, dict):
        raise BriefError("Brief must be a mapping of fields, got %r" % type(data).__name__)

    missing = [f for f in REQUIRED_FIELDS if not str(data.get(f, "")).strip()]
    if missing:
        raise BriefError(
            "Brief is missing required field(s): " + ", ".join(missing)
        )

    return Brief(**{f: str(data[f]).strip() for f in REQUIRED_FIELDS})


def from_dict(data: dict) -> Brief:
    """Build a Brief from an in-memory mapping (e.g. CLI flags)."""
    return _coerce(data)


def from_file(path: str | Path) -> Brief:
    """Load a brief from a YAML or JSON file (FR1, --input)."""
    path = Path(path)
    if not path.exists():
        raise BriefError(f"Brief file not found: {path}")

    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()

    if suffix in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise BriefError(
                "Reading YAML briefs requires PyYAML. Install it, or use a .json brief."
            ) from exc
        data = yaml.safe_load(text)
    elif suffix == ".json":
        data = json.loads(text)
    else:
        # Try JSON first, then YAML, so extension-less files still work.
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            try:
                import yaml  # type: ignore

                data = yaml.safe_load(text)
            except Exception as exc:
                raise BriefError(
                    f"Could not parse brief {path} as JSON or YAML."
                ) from exc

    return _coerce(data)
