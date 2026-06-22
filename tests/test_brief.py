import json

import pytest

from indic_voice import brief as brief_mod
from indic_voice.brief import BriefError

GOOD = {
    "language": "Hinglish",
    "use_case": "outbound dental appointment reminder",
    "user_persona": "busy 35-yr-old professional, low patience",
    "agent_persona": "Riya, a warm clinic assistant",
    "tonality": "warm but crisp",
}


def test_from_dict_ok():
    b = brief_mod.from_dict(GOOD)
    assert b.language == "Hinglish"
    assert b.as_dict() == GOOD


def test_missing_field_raises():
    bad = dict(GOOD)
    del bad["tonality"]
    with pytest.raises(BriefError) as exc:
        brief_mod.from_dict(bad)
    assert "tonality" in str(exc.value)


def test_blank_field_raises():
    bad = dict(GOOD, language="   ")
    with pytest.raises(BriefError):
        brief_mod.from_dict(bad)


def test_from_json_file(tmp_path):
    p = tmp_path / "brief.json"
    p.write_text(json.dumps(GOOD), encoding="utf-8")
    b = brief_mod.from_file(p)
    assert b.use_case == GOOD["use_case"]


def test_missing_file_raises(tmp_path):
    with pytest.raises(BriefError):
        brief_mod.from_file(tmp_path / "nope.json")


def test_from_yaml_file(tmp_path):
    yaml = pytest.importorskip("yaml")
    p = tmp_path / "brief.yaml"
    p.write_text(yaml.safe_dump(GOOD), encoding="utf-8")
    b = brief_mod.from_file(p)
    assert b.agent_persona == GOOD["agent_persona"]
