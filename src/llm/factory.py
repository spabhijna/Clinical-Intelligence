"""LLM provider factory.

``LLMFactory.create`` reads ``LLM_PROVIDER`` from application settings and
returns a ready-to-use ``LLMClient`` instance.

Adding a new provider
---------------------
1. Implement ``LLMClient`` in ``src/llm/<provider>.py``.
2. Add a branch here in ``_PROVIDER_MAP`` (or in ``create``).
3. Add the required API key / model fields to ``src/core/config.py``.
4. No other files need to change.
"""

import logging
from typing import TYPE_CHECKING

from .base import LLMClient

if TYPE_CHECKING:
    from ..core.config import Settings

logger = logging.getLogger(__name__)


class LLMFactory:
    """Instantiates the correct ``LLMClient`` based on ``settings.LLM_PROVIDER``.

    Example usage::

        from src.llm import LLMFactory
        from src.core.config import settings

        llm = LLMFactory.create(settings)
        text = await llm.generate(prompt="Hello")
    """

    @staticmethod
    def create(settings: "Settings") -> LLMClient:
        """Return a provider-specific ``LLMClient`` instance.

        Args:
            settings: The application ``Settings`` singleton.  Must expose
                ``LLM_PROVIDER``, ``MODEL_NAME``, ``GEMINI_API_KEY``, and
                ``GROQ_API_KEY``.

        Returns:
            A concrete ``LLMClient`` instance ready for async calls.

        Raises:
            ValueError: If ``settings.LLM_PROVIDER`` is not a recognised
                provider string.
        """
        provider = settings.LLM_PROVIDER.lower().strip()
        logger.info(
            "LLMFactory: initialising provider=%r model=%r",
            provider,
            settings.MODEL_NAME,
        )

        if provider == "gemini":
            from .gemini import GeminiClient

            return GeminiClient(
                api_key=settings.GEMINI_API_KEY,
                model_name=settings.MODEL_NAME,
            )

        if provider == "groq":
            from .groq import GroqClient

            if not settings.GROQ_API_KEY:
                raise ValueError(
                    "LLM_PROVIDER is set to 'groq' but GROQ_API_KEY is empty. "
                    "Set GROQ_API_KEY in your environment or .env file."
                )
            return GroqClient(
                api_key=settings.GROQ_API_KEY,
                model_name=settings.MODEL_NAME,
            )

        raise ValueError(
            f"Unknown LLM_PROVIDER: {provider!r}. Supported values: 'gemini', 'groq'."
        )
