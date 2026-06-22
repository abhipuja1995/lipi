"""Provider-agnostic LLM client (FR2).

One `LLMClient` interface, two providers: Anthropic (default) and OpenAI.
Swap via config.yaml `llm.provider`. Each provider resolves its key from the
environment and fails loudly if absent (FR9).
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod


class LLMError(RuntimeError):
    """Raised for missing keys, missing SDKs, or provider failures (FR9)."""


class LLMClient(ABC):
    def __init__(self, model: str, max_tokens: int = 16000):
        self.model = model
        self.max_tokens = max_tokens

    @abstractmethod
    def complete(self, prompt: str, system: str | None = None) -> str:
        """Return the model's text response for a single user prompt."""

    def repair(self, prompt: str, broken: str, error: str) -> str:
        """Ask the model to fix a broken Mermaid block (FR4)."""
        fix_prompt = (
            "The Mermaid `flowchart TD` block below failed validation.\n"
            f"Validator errors:\n{error}\n\n"
            "Here is the block that failed:\n```mermaid\n"
            f"{broken}\n```\n\n"
            "Return ONLY a corrected, syntactically valid Mermaid `flowchart TD` "
            "code block inside a ```mermaid fence. Preserve the intent: rounded "
            "`[]` nodes for agent turns, `{}` diamonds for caller decisions, and "
            "every path must reach an END node. Do not add commentary."
        )
        return self.complete(fix_prompt)


class AnthropicClient(LLMClient):
    DEFAULT_MODEL = "claude-opus-4-8"

    def __init__(self, model: str | None = None, max_tokens: int = 16000):
        super().__init__(model or self.DEFAULT_MODEL, max_tokens)
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise LLMError(
                "ANTHROPIC_API_KEY is not set. Export it or add it to .env."
            )
        try:
            import anthropic  # type: ignore
        except ImportError as exc:
            raise LLMError(
                "The 'anthropic' package is required. Install with: pip install anthropic"
            ) from exc
        self._anthropic = anthropic
        self._client = anthropic.Anthropic()

    def complete(self, prompt: str, system: str | None = None) -> str:
        kwargs = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            # Adaptive thinking is the recommended setting on Opus 4.8.
            thinking={"type": "adaptive"},
            messages=[{"role": "user", "content": prompt}],
        )
        if system:
            kwargs["system"] = system
        try:
            # Stream and collect — robust against long generations / timeouts.
            with self._client.messages.stream(**kwargs) as stream:
                message = stream.get_final_message()
        except self._anthropic.APIError as exc:  # type: ignore[attr-defined]
            raise LLMError(f"Anthropic API error: {exc}") from exc

        return "".join(
            block.text for block in message.content if block.type == "text"
        ).strip()


class OpenAIClient(LLMClient):
    DEFAULT_MODEL = "gpt-4o"

    def __init__(self, model: str | None = None, max_tokens: int = 16000):
        super().__init__(model or self.DEFAULT_MODEL, max_tokens)
        if not os.environ.get("OPENAI_API_KEY"):
            raise LLMError(
                "OPENAI_API_KEY is not set. Export it or add it to .env."
            )
        try:
            import openai  # type: ignore
        except ImportError as exc:
            raise LLMError(
                "The 'openai' package is required. Install with: pip install openai"
            ) from exc
        self._openai = openai
        self._client = openai.OpenAI()

    def complete(self, prompt: str, system: str | None = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=messages,
            )
        except Exception as exc:  # openai raises a family of errors
            raise LLMError(f"OpenAI API error: {exc}") from exc
        return (resp.choices[0].message.content or "").strip()


_PROVIDERS = {
    "anthropic": AnthropicClient,
    "openai": OpenAIClient,
}


def make_client(provider: str, model: str | None = None, max_tokens: int = 16000) -> LLMClient:
    provider = (provider or "anthropic").lower()
    if provider not in _PROVIDERS:
        raise LLMError(
            f"Unknown LLM provider {provider!r}. Choose from: {', '.join(_PROVIDERS)}"
        )
    return _PROVIDERS[provider](model=model, max_tokens=max_tokens)
