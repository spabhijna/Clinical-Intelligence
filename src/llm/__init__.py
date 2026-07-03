"""LLM provider abstraction layer for the Clinical Intake Agent.

This package exposes a single abstract interface (``LLMClient``) and a factory
(``LLMFactory``) that instantiates the correct concrete provider based on the
application configuration.

Supported providers
-------------------
- ``"gemini"`` — Google Gemini via the ``google-genai`` SDK (default).
- ``"groq"``   — Groq Cloud via the ``groq`` SDK.

Adding a new provider
---------------------
1. Create ``src/llm/<provider>.py`` implementing ``LLMClient``.
2. Register it in ``src/llm/factory.py``.
3. Add its API key / model name fields to ``src/core/config.py``.
4. No other files need to change.
"""

from .base import LLMClient
from .factory import LLMFactory

__all__ = ["LLMClient", "LLMFactory"]
