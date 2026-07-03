"""Groq Cloud implementation of ``LLMClient``.

All ``groq`` SDK imports are confined to this module.  No other part of the
application imports from ``groq`` directly.

Note on structured output
-------------------------
Groq does not support Pydantic-schema-level structured output enforcement in
the same way Gemini does.  When ``response_schema`` is passed, this client
logs a debug notice and ignores it.  The engine layer's own JSON parsing
pipeline (``_strip_markdown_fences`` → ``_parse_json`` → ``_validate_schema``)
still validates and coerces the response into the expected structure.
"""

import logging
from typing import Optional

from groq import AsyncGroq

from .base import LLMClient

logger = logging.getLogger(__name__)


class GroqClient(LLMClient):
    """``LLMClient`` implementation backed by the Groq Cloud API.

    Uses the async ``groq`` Python SDK.  Sends prompts as a standard
    ``messages`` list with an optional system role message.

    Example usage::

        client = GroqClient(api_key="gsk_...", model_name="llama-3.3-70b-versatile")
        text = await client.generate(
            prompt="Extract the patient information from: ...",
            system_prompt="You are a clinical data extraction assistant.",
            temperature=0.0,
        )
    """

    def __init__(self, api_key: str, model_name: str) -> None:
        """Initialise the Groq async client.

        Args:
            api_key: Groq Cloud API key (from ``settings.GROQ_API_KEY``).
            model_name: Groq model identifier
                (e.g. ``"llama-3.3-70b-versatile"``).
        """
        self._client = AsyncGroq(api_key=api_key)
        self._model_name = model_name

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        response_schema: Optional[type] = None,
        temperature: float = 0.0,
    ) -> str:
        """Send *prompt* to Groq and return the assistant message content.

        Args:
            prompt: The fully-rendered user prompt string.
            system_prompt: Optional system message prepended to the
                conversation.
            response_schema: Ignored by this provider.  The engine's own JSON
                parsing pipeline handles schema validation.
            temperature: Sampling temperature.

        Returns:
            The assistant's reply as a plain string.

        Raises:
            Exception: Any ``groq`` SDK error is re-raised as-is so the engine
                layer can handle it and emit an appropriate log.
        """
        if response_schema is not None:
            logger.debug(
                "GroqClient: response_schema=%s is not natively enforced by Groq; "
                "structured output relies on the prompt and engine-layer JSON parsing.",
                response_schema.__name__,
            )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        completion = await self._client.chat.completions.create(
            model=self._model_name,
            messages=messages,
            temperature=temperature,
            max_tokens=1024,
        )

        raw: str = completion.choices[0].message.content or ""
        logger.debug(
            "GroqClient.generate: model=%s temperature=%.1f len=%d",
            self._model_name,
            temperature,
            len(raw),
        )
        return raw
