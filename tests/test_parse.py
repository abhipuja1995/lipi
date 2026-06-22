from indic_voice import parse

SAMPLE = """## 1. FLOW DIAGRAM
```mermaid
flowchart TD
    G[Greeting and intro] --> D1{Is this a good time?}
    D1 -->|yes| C[Confirm appointment]
    D1 -->|busy| E2[END - callback]
    C --> E1[END - booked]
```

## 2. SCRIPT
### G
Namaste, Riya bol rahi hoon clinic se.

### C
Aapka appointment kal five o'clock ke liye confirm kar doon?

## 3. VOICE CAPTION
A warm female voice, medium pitch, calm and friendly, neutral Indian accent.

## 4. TONALITY VARIANTS
### VARIANT: brisk and formal
#### G
Namaste, main Riya, clinic se.

### VARIANT: super casual
#### G
Hi, Riya here from the clinic!
"""


def test_parse_all_sections():
    r = parse.parse_response(SAMPLE)
    assert not r.missing()
    assert "flowchart TD" in r.flow
    assert r.voice_caption.startswith("A warm female voice")
    assert "VARIANT" in r.variants


def test_script_nodes_extracted():
    r = parse.parse_response(SAMPLE)
    assert set(r.script_nodes) == {"G", "C"}
    assert "Namaste" in r.script_nodes["G"]


def test_mermaid_extracted_without_section_headers():
    text = "```mermaid\nflowchart TD\n  A[x] --> B[END]\n```"
    assert "flowchart TD" in parse.extract_mermaid(text)


def test_variant_names():
    r = parse.parse_response(SAMPLE)
    names = parse.variant_names(r.variants)
    assert names == ["brisk and formal", "super casual"]


def test_empty_raises():
    import pytest

    with pytest.raises(parse.ParseError):
        parse.parse_response("   ")
