# Indic Voice Script Generator

Turn a short brief into a **branching conversation flow** (Mermaid), a
**branch-keyed spoken script**, an **Indic-Parler-TTS voice caption**, and **two
alternate-tonality variants** — for voice agents in Indian languages.

Built for product/CX teams and developers shipping Indian-language voice agents
(appointment reminders, support, sales follow-up, surveys) who need consistent,
branch-aware scripts fast without hand-writing every fork.

## What you get per run

A single timestamped Markdown file in `out/` containing:

1. A valid `flowchart TD` Mermaid diagram with caller-decision branches, every path ending at an `END` node.
2. The spoken script grouped under each flow node ID.
3. A one-line Indic-Parler-TTS voice caption matching the tonality.
4. Two alternate-tonality variants of the script (same flow).

Optionally: an SVG of the diagram (`--render`) and a synthesized WAV (`--tts`).

## Two ways to use it

- **CLI** (this Python package) — full pipeline with Mermaid validation, repair,
  rendering, and TTS. See below.
- **Claude Code plugin** — a tool-free skill that produces the same four outputs
  through prompting, and also works pasted into Gemini / ChatGPT. This repo is a
  Claude Code marketplace:

  ```
  /plugin marketplace add abhipuja1995/lipi
  /plugin install indic-voice-flow@lipi
  ```

  See [skill/README.md](skill/README.md) for details and the
  Claude / Gemini / ChatGPT instructions.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .                 # core (PyYAML)
pip install -e ".[anthropic]"    # default LLM provider
# pip install -e ".[openai]"     # alternative provider
# pip install -e ".[dev]"        # pytest
```

Copy `.env.example` to `.env` and add the key for your provider:

```bash
cp .env.example .env             # then set ANTHROPIC_API_KEY
```

## Usage

```bash
# Minimal — flags
indic-voice \
  --language Hinglish \
  --use-case "outbound dental appointment reminder" \
  --user-persona "busy 35-yr-old professional, low patience" \
  --agent-persona "Riya, a warm clinic assistant" \
  --tonality "warm but crisp"

# From a file, with SVG render + audio
indic-voice --input briefs/dental.yaml --render --tts

# Inspect the prompt without calling the LLM
indic-voice --input briefs/dental.yaml --dry-run
```

Required brief fields: `language`, `use_case`, `user_persona`, `agent_persona`,
`tonality`. Provide them as flags or in a YAML/JSON file via `--input`.

## Configuration

`config.yaml` selects backends; `.env` holds keys. CLI flags
(`--provider`, `--model`, `--out-dir`) override config per run.

```yaml
llm:
  provider: anthropic        # anthropic | openai
  model: claude-opus-4-8
  max_tokens: 16000
tts:
  backend: sarvam            # sarvam | indic_parler
  speaker: meera
output:
  dir: out
```

## How it works

```
brief (CLI/YAML) → prompt builder → LLM client → response parser
                                                       │
                    ┌──────────────────────────────────┼───────────────┐
              mermaid validator (parse, repair)   script + caption   variants
                    │                                   │               │
              optional mmdc render            markdown writer ◄─────────┘
                    │                                   │
              out/<run>.svg                  out/<run>.md  (+ optional .wav)
```

Generation is provider-agnostic behind one `LLMClient` interface
(`src/indic_voice/llm.py`) and one `TTSClient` interface (`src/indic_voice/tts.py`),
so backends swap via config.

### Mermaid validity (FR4 / FR5)

There is no pure-Python Mermaid parser, so validation has two layers:

- A **structural validator** (always available) checks the `flowchart TD`
  header, parses nodes and edges, verifies every terminating path lands on an
  `END` node, and cross-checks that script node IDs exist in the diagram.
- The **`mmdc` CLI** provides a stricter pass when `--render` is used and the
  binary is installed; it skips gracefully when absent.

On a structural error, the broken diagram and the validator's messages are sent
back to the LLM **once** for repair, then re-validated. Flow/ID mismatches are
surfaced as warnings.

### TTS status (v1)

`--tts` synthesis is **stubbed** behind a real interface. It writes a
`<run>.tts.txt` sidecar with the voice caption and the main-path lines that
*would* be synthesized, and reports that audio is stubbed. To enable real audio,
implement `synthesize()` in `SarvamTTS` or `IndicParlerTTS` in
`src/indic_voice/tts.py` — nothing else changes.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 2 | Missing/invalid brief field |
| 3 | LLM provider/key unavailable or API error |
| 4 | Could not parse the LLM response |

## Development

```bash
pip install -e ".[dev]"
pytest -q
```

## Project layout

```
indic-voice-scripts/
├── prompts/generate.md        # the generation prompt (interpolated per run)
├── src/indic_voice/
│   ├── cli.py                 # entry point, wires the pipeline
│   ├── brief.py               # load/validate the brief
│   ├── prompt.py              # interpolate the prompt template
│   ├── llm.py                 # LLMClient interface + Anthropic/OpenAI
│   ├── parse.py               # split response into 4 sections
│   ├── mermaid.py             # validate + repair + render
│   ├── tts.py                 # TTSClient interface + backends (stubbed)
│   └── writer.py              # markdown/svg/wav output
├── tests/                     # brief, parse, mermaid
├── briefs/dental.yaml         # example brief
└── out/                       # generated runs (gitignored)
```
