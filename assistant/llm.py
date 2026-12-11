"""Language model clients.

`GeminiClient` talks to the Gemini API. `FakeClient` returns prepared answers, so every test runs
offline, for free, and gives the same result every time.
"""
import os
from dataclasses import dataclass
from typing import Callable, Protocol

from .prompts import EXPLAIN_SYSTEM, EXTRACTION_SYSTEM
from .schema import Extraction


class QuotaExceeded(Exception):
    """The model provider refused the request because a rate limit or daily quota was reached."""


class LLMClient(Protocol):
    model: str

    def extract(self, conversation: str) -> Extraction: ...

    def explain(self, facts: str, language: str) -> str: ...


class GeminiClient:
    def __init__(self, model: str | None = None, api_key: str | None = None):
        from google import genai  # imported here so tests don't need the SDK configured

        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
        self._client = genai.Client(api_key=api_key or os.environ["GEMINI_API_KEY"])

    def _generate(self, system: str, contents: str, schema=None):
        from google.genai import errors, types

        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0,
            response_mime_type="application/json" if schema else "text/plain",
            response_schema=schema,
        )
        try:
            return self._client.models.generate_content(model=self.model, contents=contents, config=config)
        except errors.APIError as e:
            if e.code == 429:
                raise QuotaExceeded(str(e)) from e
            raise

    def extract(self, conversation: str) -> Extraction:
        response = self._generate(EXTRACTION_SYSTEM, conversation, schema=Extraction)
        if response.parsed is None:
            return Extraction.model_validate_json(response.text)
        return response.parsed

    def explain(self, facts: str, language: str) -> str:
        return self._generate(EXPLAIN_SYSTEM.format(language=language), facts).text.strip()


@dataclass
class FakeClient:
    """Test double: `extractions` maps a phrase in the conversation to the extraction to return."""

    extractions: dict[str, Extraction]
    explanation: Callable[[str, str], str] | None = None
    model: str = "fake"

    def extract(self, conversation: str) -> Extraction:
        for phrase, extraction in self.extractions.items():
            if phrase in conversation:
                return extraction
        raise KeyError(f"FakeClient has no extraction for: {conversation[:80]}")

    def explain(self, facts: str, language: str) -> str:
        if self.explanation is None:
            raise RuntimeError("explanations disabled")
        return self.explanation(facts, language)
