"""Response Generation Engine for the Pre-Visit AI Voice Intake Agent.

This module converts deterministic routing decisions (ActionIntent) into natural,
empathetic spoken responses for the patient.

Strict responsibilities:
  - Receive a routing decision from reasoning.py.
  - Build and render the response generation prompt.
  - Call the configured LLM to produce spoken text.
  - Return an AgentResponse.

This module MUST NOT:
  - Extract clinical information from patient messages.
  - Modify or mutate ConversationState.
  - Perform dialogue routing or stage transitions.
  - Validate collected clinical information.
  - Decide what information should be collected next — that is reasoning.py's job.
"""

import logging
from typing import Optional, Tuple

from src.core.models import (
    ConversationState,
)
from src.engine.prompts import RESPONSE_GENERATION_PROMPT
from src.engine.reasoning import ActionIntent
from src.llm.base import LLMClient

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Safe fallback responses — used when Gemini fails or returns empty output
# ---------------------------------------------------------------------------

_FALLBACK_RESPONSE = "I'm sorry, I had a little trouble with that. Could you please repeat what you said?"

_END_SESSION_FALLBACK = "Thank you for your time. I've recorded your information, and your chart is ready for the doctor."


class GenerationEngine:
    """Converts routing decisions into natural spoken patient responses.

    This engine is stateless — it holds only the injected ``LLMClient``. It
    determines **how** to say something; it never determines **what** to ask
    (that is reasoning.py's exclusive responsibility).

    Example usage::

        llm = LLMFactory.create(settings)
        engine = GenerationEngine(llm=llm)
        response = await engine.generate(
            state=conversation_state,
            intent=ActionIntent.ASK_MISSING_FIELD,
            field_to_collect="patient_info.name",
        )
    """

    def __init__(self, llm: LLMClient) -> None:
        """Initialise the engine with a dependency-injected LLM client.

        Args:
            llm: Any ``LLMClient`` implementation (Gemini, Groq, …).
        """
        self._llm: LLMClient = llm

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate(
        self,
        state: ConversationState,
        intent: ActionIntent,
        field_to_collect: Optional[str] = None,
    ) -> Tuple[str, ConversationState]:
        """Generate a natural spoken response and return the updated state.

        The updated state has ``dialogue_state.current_question`` set to the
        generated response text, so the graph can persist it.

        Pipeline:
            1. Render the RESPONSE_GENERATION_PROMPT with current state, intent,
               and target field.
            2. Call Gemini to produce a spoken reply.
            3. Strip any accidental markdown fences or whitespace.
            4. Validate the response is non-empty; fall back gracefully if not.
            5. Return (spoken_text, updated_state).

        Args:
            state: The current read-only ConversationState.
            intent: The routing decision produced by reasoning.py.
            field_to_collect: The specific field name the agent needs to ask
                about next (e.g. ``"patient_info.name"``), or ``None`` if the
                intent does not target a specific field.

        Returns:
            A tuple of (spoken_response_text, state_copy_with_question_updated).
            The state is never mutated in place.
        """
        spoken_text = await self._call_llm_for_response(state, intent, field_to_collect)

        # Record the generated question in dialogue state (immutable copy)
        state_copy = state.model_copy(deep=True)
        state_copy.dialogue_state.current_question = spoken_text

        return spoken_text, state_copy

    # ------------------------------------------------------------------
    # Private pipeline steps
    # ------------------------------------------------------------------

    def _render_prompt(
        self,
        state: ConversationState,
        intent: ActionIntent,
        field_to_collect: Optional[str],
    ) -> str:
        """Render the response generation prompt with current context.

        Formats the ``RESPONSE_GENERATION_PROMPT`` template with the serialised
        conversation state, the routing intent, and the target field.

        Args:
            state: The current ConversationState serialised as JSON.
            intent: The ActionIntent routing decision.
            field_to_collect: The target clinical field, or ``None``.

        Returns:
            A fully formatted prompt string ready for the LLM.
        """
        return RESPONSE_GENERATION_PROMPT.format(
            conversation_state=state.model_dump_json(indent=2),
            action_intent=intent.value,
            field_to_collect=field_to_collect or "N/A",
        )

    async def _call_llm_for_response(
        self,
        state: ConversationState,
        intent: ActionIntent,
        field_to_collect: Optional[str],
    ) -> str:
        """Send the generation prompt to the configured LLM and return spoken reply.

        Returns a safe, pre-defined fallback string if the LLM fails, times out,
        or returns an empty response. Never raises — the API layer must never
        crash due to a generation failure.

        Args:
            state: The current ConversationState.
            intent: The routing intent from reasoning.py.
            field_to_collect: The target field, or ``None``.

        Returns:
            A non-empty spoken response string.
        """
        # Select a context-appropriate fallback in case of failure
        fallback = (
            _END_SESSION_FALLBACK
            if intent == ActionIntent.END_SESSION
            else _FALLBACK_RESPONSE
        )

        try:
            prompt = self._render_prompt(state, intent, field_to_collect)

            raw: str = (
                await self._llm.generate(
                    prompt=prompt,
                    temperature=0.7,  # Allow natural, varied phrasing
                )
            ).strip()

        except Exception as exc:
            logger.error(
                "LLM response generation failed for intent=%s field=%s: %s",
                intent.value,
                field_to_collect,
                exc,
                exc_info=True,
            )
            return fallback

        if not raw:
            logger.warning(
                "Gemini returned an empty generation response for intent=%s field=%s",
                intent.value,
                field_to_collect,
            )
            return fallback

        # Strip any accidental markdown fences (e.g. ``` ... ```)
        cleaned = self._strip_markdown_fences(raw)
        if not cleaned:
            logger.warning(
                "Response was empty after stripping markdown. intent=%s", intent.value
            )
            return fallback

        logger.debug(
            "Generated response: intent=%s field=%s response=%r",
            intent.value,
            field_to_collect,
            cleaned[:120],
        )
        return cleaned

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        """Remove optional ``` fences that the model may accidentally include.

        Response generation outputs plain conversational text, not code or JSON.
        Some model versions occasionally wrap output in fences regardless.

        Args:
            text: The raw response string from Gemini.

        Returns:
            Cleaned plain text with fences removed.
        """
        stripped = text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            inner = lines[1:] if len(lines) > 1 else lines
            if inner and inner[-1].strip() == "```":
                inner = inner[:-1]
            stripped = "\n".join(inner).strip()
        return stripped
