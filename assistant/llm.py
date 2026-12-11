"""Language model clients.

`GeminiClient` talks to the Gemini API. `FakeClient` returns prepared answers, so every test runs
offline, for free, and gives the same result every time.
"""
import json
import os
import time
from dataclasses import dataclass
from typing import Callable, Protocol

from .prompts import EXPLAIN_SYSTEM, EXTRACTION_SYSTEM
from .schema import Extraction


class QuotaExceeded(Exception):
    """The model provider refused the request because a rate limit or daily quota was reached."""


class ModelUnavailable(Exception):
    """The model is temporarily overloaded or down, even after retrying."""


class LLMClient(Protocol):
    model: str

    def extract(self, conversation: str) -> Extraction: ...

    def explain(self, facts: str, language: str) -> str: ...


class GeminiClient:
    def __init__(self, model: str | None = None, api_key: str | None = None, retry_delays: tuple[float, ...] = (5, 15, 30)):
        from google import genai  # imported here so tests don't need the SDK configured

        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self._client = genai.Client(api_key=api_key or os.environ["GEMINI_API_KEY"])
        self.retry_delays = retry_delays

    @property
    def is_gemma(self) -> bool:
        return self.model.startswith("gemma")

    def _generate(self, system: str, contents: str, schema=None):
        from google.genai import errors, types

        if self.is_gemma:
            # Gemma models on the Gemini API don't take system instructions or a response schema,
            # so both go into the prompt and the JSON is parsed from the text.
            if schema is not None:
                system += ("\n\nReply with only a JSON object (no code fences) matching this JSON schema:\n"
                           + json.dumps(schema.model_json_schema()))
            contents, config = f"{system}\n\n---\n\n{contents}", types.GenerateContentConfig(temperature=0)
        else:
            config = types.GenerateContentConfig(
                system_instruction=system,
                temperature=0,
                response_mime_type="application/json" if schema else "text/plain",
                response_schema=schema,
            )
        # Free models are sometimes overloaded (503). Wait and retry a few times before giving up.
        for attempt, delay in enumerate((*self.retry_delays, None)):
            try:
                return self._client.models.generate_content(model=self.model, contents=contents, config=config)
            except errors.APIError as e:
                if e.code == 429:
                    raise QuotaExceeded(str(e)) from e
                if e.code is None or e.code < 500:
                    raise
                if delay is None:
                    raise ModelUnavailable(str(e)) from e
                time.sleep(delay)

    def extract(self, conversation: str) -> Extraction:
        response = self._generate(EXTRACTION_SYSTEM, conversation, schema=Extraction)
        parsed = None if self.is_gemma else response.parsed
        if parsed is None:
            text = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            return Extraction.model_validate_json(text)
        return parsed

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
