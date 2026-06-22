"""Provider-agnostic TTS client (FR8).

v1 status: synthesis is STUBBED behind a real interface. `--tts` writes a
`.tts.txt` sidecar capturing the voice caption and the main-path lines that
*would* be synthesized, then reports that audio is stubbed. Two backends are
wired (Sarvam API, Indic-Parler-TTS) so a real implementation drops in by
filling `synthesize()` — the CLI and writer code need not change.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path


class TTSError(RuntimeError):
    pass


class TTSResult:
    def __init__(self, audio_path: str | None, sidecar_path: str | None, message: str, synthesized: bool):
        self.audio_path = audio_path
        self.sidecar_path = sidecar_path
        self.message = message
        self.synthesized = synthesized


class TTSClient(ABC):
    name = "base"

    def __init__(self, **options):
        self.options = options

    @abstractmethod
    def synthesize(self, text: str, caption: str, out_wav: str | Path) -> str:
        """Synthesize `text` (steered by `caption`) to a WAV file. Return its path.

        Real backends implement this. v1 stubs raise TTSError so the CLI falls
        back to writing the sidecar.
        """

    def run(self, text: str, caption: str, out_wav: str | Path) -> TTSResult:
        """Attempt synthesis; on a stub/unavailable backend, write the sidecar."""
        out_wav = Path(out_wav)
        sidecar = out_wav.with_suffix(".tts.txt")
        sidecar.write_text(
            f"# Voice caption (TTS steering)\n{caption}\n\n"
            f"# Main-path lines to synthesize ({self.name})\n{text}\n",
            encoding="utf-8",
        )
        try:
            audio = self.synthesize(text, caption, out_wav)
            return TTSResult(audio, str(sidecar), f"Synthesized audio to {audio}", True)
        except TTSError as exc:
            return TTSResult(None, str(sidecar), f"{exc} Wrote sidecar to {sidecar}.", False)


class SarvamTTS(TTSClient):
    name = "sarvam"

    def __init__(self, **options):
        super().__init__(**options)
        self.api_key = os.environ.get("SARVAM_API_KEY", "")

    def synthesize(self, text: str, caption: str, out_wav: str | Path) -> str:
        # STUB: wire the Sarvam TTS REST call here (uses self.api_key and
        # self.options['speaker']). Until then, signal stub status.
        raise TTSError("Sarvam TTS backend is stubbed in v1 (no audio synthesized).")


class IndicParlerTTS(TTSClient):
    name = "indic_parler"

    def synthesize(self, text: str, caption: str, out_wav: str | Path) -> str:
        # STUB: load ai4bharat/indic-parler-tts via transformers, pass `caption`
        # as the description prompt and `text` as the input, write the WAV here.
        raise TTSError("Indic-Parler-TTS backend is stubbed in v1 (no audio synthesized).")


_BACKENDS = {
    "sarvam": SarvamTTS,
    "indic_parler": IndicParlerTTS,
}


def make_tts(backend: str, **options) -> TTSClient:
    backend = (backend or "sarvam").lower()
    if backend not in _BACKENDS:
        raise TTSError(
            f"Unknown TTS backend {backend!r}. Choose from: {', '.join(_BACKENDS)}"
        )
    return _BACKENDS[backend](**options)
