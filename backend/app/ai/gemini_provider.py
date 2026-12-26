from __future__ import annotations

from app.ai.base import SynthesisInput, SynthesisOutput
from app.ai.local_provider import LocalDeterministicProvider


class GeminiProvider:
    """
    Placeholder adapter for future Gemini integration via Google Cloud credits.

    Intentionally makes NO external API calls and requires NO billing during local development.
    To activate later:
      1. Install `google-genai`.
      2. Set `AI_PROVIDER=gemini` and `GEMINI_API_KEY` in `backend/.env`.
      3. Replace the stub body below with structured JSON prompting against `self.model`.
    """

    name = "gemini-stub-fallback"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key
        self.model = model
        self._fallback = LocalDeterministicProvider()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key.strip())

    def synthesize(self, payload: SynthesisInput) -> SynthesisOutput:
        result = self._fallback.synthesize(payload)
        return SynthesisOutput(
            provider_name=f"{self.model} (local-fallback)" if self.is_configured else self.name,
            executive_summary=result.executive_summary,
            rationale_points=result.rationale_points,
        )


def get_ai_provider(provider_name: str, api_key: str = "", model: str = "gemini-2.5-flash") -> LocalDeterministicProvider | GeminiProvider:
    if provider_name.strip().lower() == "gemini":
        return GeminiProvider(api_key=api_key, model=model)
    return LocalDeterministicProvider()
