"""Google Gemini implementation of ``LLMClient``.

All ``google.genai`` imports are confined to this module.  No other part of
the application imports from ``google.genai`` directly.
"""

import logging
from typing import Optional

from google import genai
from google.genai import types as genai_types

from .base import LLMClient

logger = logging.getLogger(__name__)


class GeminiClient(LLMClient):
    """``LLMClient`` implementation backed by the Google Gemini API.

    Uses the async ``google.genai`` SDK.  Supports native structured-output
    enforcement via ``response_schema`` when the caller supplies a Pydantic
    model class.

    Example usage::

        client = GeminiClient(api_key="AIza...", model_name="gemini-2.5-flash")
        text = await client.generate(prompt="Hello", temperature=0.7)
    """

    def __init__(self, api_key: str, model_name: str) -> None:
        """Initialise the Gemini client.

        Args:
            api_key: Google AI API key (from ``settings.GEMINI_API_KEY``).
            model_name: Gemini model identifier (e.g. ``"gemini-2.5-flash"``).
        """
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        response_schema: Optional[type] = None,
        temperature: float = 0.0,
    ) -> str:
        """Send *prompt* to Gemini and return the raw text response.

        When ``response_schema`` is provided, the request is configured with
        ``response_mime_type="application/json"`` and the schema class, which
        causes Gemini to return well-formed JSON that conforms to the schema.

        Args:
            prompt: The fully-rendered prompt string.
            system_prompt: Optional system instruction (passed via
                ``GenerateContentConfig.system_instruction``).
            response_schema: Optional Pydantic model class for structured JSON
                output enforcement.
            temperature: Sampling temperature.

        Returns:
            The raw text content of the Gemini response.

        Raises:
            Exception: Any ``google.genai`` SDK error is re-raised as-is so
                the engine layer can handle it and emit an appropriate log.
        """
        config_kwargs: dict = {"temperature": temperature}

        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt

        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema

        if response_schema is None:
            # Plain text generation (e.g. response generation)
            config_kwargs["max_output_tokens"] = 1024

        config = genai_types.GenerateContentConfig(**config_kwargs)

        response = await self._client.aio.models.generate_content(
            model=self._model_name,
            contents=prompt,
            config=config,
        )

        raw: str = response.text or ""
        logger.debug(
            "GeminiClient.generate: model=%s temperature=%.1f schema=%s len=%d",
            self._model_name,
            temperature,
            response_schema.__name__ if response_schema else "None",
            len(raw),
        )
        return raw
