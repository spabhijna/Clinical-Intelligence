"""Abstract LLM client interface.

All LLM provider implementations must subclass ``LLMClient`` and implement
the single async ``generate`` method.  Extraction and generation engines
accept only this interface — they contain zero provider-specific imports.
"""

from abc import ABC, abstractmethod
from typing import Optional


class LLMClient(ABC):
    """Provider-agnostic interface for language model calls.

    Implementations
    ---------------
    - :class:`src.llm.gemini.GeminiClient`
    - :class:`src.llm.groq.GroqClient`

    Contract
    --------
    - Implementations MUST be async-safe.
    - Implementations MUST return a non-empty string on success.
    - Implementations MUST raise an appropriate exception (e.g.
      ``InvalidLLMResponseError``) on failure — they MUST NOT swallow errors
      silently.  Error handling / fallbacks live in the engine layer.
    - ``response_schema`` is an optional hint for providers that support
      native structured-output enforcement (e.g. Gemini).  Providers that do
      not support it (e.g. Groq) MUST ignore the parameter gracefully — the
      engine's own JSON parsing pipeline still validates the output.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        response_schema: Optional[type] = None,
        temperature: float = 0.0,
    ) -> str:
        """Send *prompt* to the language model and return the text reply.

        Args:
            prompt: The fully-rendered user prompt.
            system_prompt: Optional system / instruction preamble.  May be
                ignored by providers that do not support system messages in a
                separate role (rare but possible).
            response_schema: Optional Pydantic model class that the provider
                should use to constrain its output to valid JSON.  Providers
                that do not support this feature must silently ignore it.
            temperature: Sampling temperature (0.0 = deterministic,
                1.0 = creative).

        Returns:
            A non-empty text string containing the model's reply.

        Raises:
            Exception: Any provider-specific error encountered during the API
                call.  The caller (engine layer) is responsible for catching
                and handling these exceptions.
        """
