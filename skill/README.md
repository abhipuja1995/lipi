# Indic Voice Flow — portable skill

`indic-voice-flow/SKILL.md` is a single, tool-free instruction set that produces
the **exact same four outputs** as the `indic-voice` CLI — a branching Mermaid
flow, a branch-keyed script, a TTS voice caption, and two tonality variants —
purely through prompting. It runs identically on **Claude, Gemini, and ChatGPT**.

Because Gemini and ChatGPT have no Mermaid validator or repair loop, the skill
makes the model **self-validate the diagram before answering** (the "Self-validation"
section), which approximates the CLI's FR4/FR5 checks without any code.

## How to install

> The skill file lives at
> `plugins/indic-voice-flow/skills/indic-voice-flow/SKILL.md` and is **generated**
> from `prompts/generate.md` (the single source of truth shared with the CLI) by
> `scripts/build_skill.py`. Don't edit it by hand — edit the template and rebuild:
>
> ```bash
> python scripts/build_skill.py   # regenerate SKILL.md
> pytest tests/test_skill_sync.py # fails if SKILL.md is stale
> ```
>
> Only `skill/header.tmpl.md` (the YAML frontmatter) is hand-edited.

The generated file has two parts:
- **YAML frontmatter** (`name`, `description`) — used only by Claude Code / Claude Skills.
- **The body** (everything after the second `---`) — the portable instructions.

### Claude Code (plugin marketplace)
This repo is a Claude Code marketplace (`.claude-plugin/marketplace.json`).
Install the skill as a plugin:

```
/plugin marketplace add abhipuja1995/lipi
/plugin install indic-voice-flow@lipi
```

Then invoke the skill by name. Update later with `/plugin marketplace update lipi`.

### Claude (Projects / claude.ai)
Create a Project, open **Custom instructions**, and paste the **body** (skip the
frontmatter). New chats in that Project will follow it.

### ChatGPT (Custom GPT or system prompt)
- **Custom GPT:** *Explore GPTs → Create → Configure → Instructions*, paste the body.
- **Plain chat:** paste the body as your first message, then send the brief.

### Gemini (Gem)
*Gems → New Gem → Instructions*, paste the body, save. Chat with the Gem.

## How to use

Send a brief — flags-style or prose, either works:

```
language: Hinglish
use_case: outbound dental appointment reminder
user_persona: busy 35-yr-old professional, low patience
agent_persona: Riya, a warm clinic assistant
tonality: warm but crisp
```

If any of the five fields is missing, the skill asks once for the rest before
generating.

## Parity with the CLI

| Capability | CLI (`src/indic_voice`) | This skill |
|---|---|---|
| 4 sections, fixed parseable headings | ✅ | ✅ |
| Branch every reply, END on every path | ✅ prompt + validator | ✅ prompt + self-check |
| Mermaid validity | ✅ structural validator + 1-shot LLM repair | ✅ model self-validates before emitting |
| Script-ID ↔ diagram cross-check | ✅ code | ✅ self-check step 5 |
| Spoken-form, no literal translation, no invented data | ✅ | ✅ |
| Two tonality variants (same flow) | ✅ | ✅ |
| Markdown file output to `out/` | ✅ | ❌ (chat returns the Markdown; copy/save yourself) |
| SVG render / WAV synthesis | ✅ `--render` / `--tts` | ❌ (no tools in a chat assistant) |

The skill body **is** `prompts/generate.md` — generated, not copied — so there is
no drift. The CLI and the skill share one instruction body; the CLI adds a
structural validator + repair loop on top, while in a chat assistant the
self-validation checklist stands in for them. `tests/test_skill_sync.py` enforces
that the committed SKILL.md matches the current template.
