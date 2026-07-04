import logging
from typing import Optional, Protocol, Tuple, runtime_checkable

from ..core.models import ConversationState, PatientMessage
from .extraction import ExtractionEngine, ExtractionResult
from .reasoning import (
    ActionIntent,
    route_turn,
    update_medical_state_with_extraction,
)
from .validation import validate_medical_state

logger = logging.getLogger(__name__)


@runtime_checkable
class ResponseGenerator(Protocol):
    """Protocol defining the contract for response generation.

    Decouples the response generation logic (LLM template rendering/API call)
    from DialogueGraph orchestration.
    """

    async def generate(
        self,
        state: ConversationState,
        intent: ActionIntent,
        field_to_collect: Optional[str],
    ) -> Tuple[str, ConversationState]:
        """Generates conversational response and updates DialogueState.current_question.

        Args:
            state: The validated ConversationState.
            intent: The routing ActionIntent determined by reasoning.
            field_to_collect: The specific field being asked or checked.

        Returns:
            A tuple of (spoken_response_text, updated_state_with_current_question).
        """
        ...


class DialogueGraph:
    """Orchestrates the pre-visit intake dialogue graph workflow.

    Maintains linear execution sequence:
        PatientMessage -> Extraction -> Update MedicalState -> Validation -> Reasoning -> Response Generation.
    """

    def __init__(
        self,
        extraction_engine: ExtractionEngine,
        response_generator: ResponseGenerator,
        confidence_threshold: float = 0.7,
    ) -> None:
        """Initializes the dialogue graph with dependencies.

        Args:
            extraction_engine: Component handling clinical entity extraction.
            response_generator: Component handling spoken response generation.
            confidence_threshold: Threshold below which extraction is ignored.
        """
        self.extraction_engine = extraction_engine
        self.response_generator = response_generator
        self.confidence_threshold = confidence_threshold

    async def execute_turn(
        self,
        message: PatientMessage,
        state: ConversationState,
        user_accepted_review: Optional[bool] = None,
        explicit_emergency: bool = False,
    ) -> Tuple[ConversationState, ActionIntent, Optional[str], str]:
        """Executes a single turn of the conversation workflow.

        Args:
            message: The incoming user message.
            state: The current ConversationState.
            user_accepted_review: User confirmation for the final summary.
            explicit_emergency: Safety trigger for emergency bailout.

        Returns:
            A tuple of (Updated ConversationState, ActionIntent, next field_to_collect, spoken response text).
        """
        # Node 1: Extraction
        extraction_result = await self._node_extraction(message, state)

        # Node 2: Update MedicalState
        state_updated = self._node_state_update(state, extraction_result)

        # Node 3: Validation
        state_validated = self._node_validation(state_updated)

        # Node 4: Reasoning
        state_reasoned, intent, field = self._node_reasoning(
            state_validated,
            extraction_result=extraction_result,
            user_accepted_review=user_accepted_review,
            explicit_emergency=explicit_emergency,
            message=message,
        )

        # Node 5: Response Generation
        spoken_response, final_state = await self._node_response_generation(
            state_reasoned, intent, field, message
        )

        return final_state, intent, field, spoken_response

    async def _node_extraction(
        self, message: PatientMessage, state: ConversationState
    ) -> ExtractionResult:
        """Node for extracting clinical updates from PatientMessage."""
        try:
            return await self.extraction_engine.extract(message, state)
        except Exception as exc:
            logger.error(
                "Extraction failed: %s. Using fallback empty result.",
                exc,
                exc_info=True,
            )
            return ExtractionResult(
                extracted_data={},
                is_correction=False,
                is_off_topic=False,
                confidence=0.0,
            )

    def _node_state_update(
        self, state: ConversationState, extraction_result: ExtractionResult
    ) -> ConversationState:
        """Node for merging extracted clinical data into MedicalState (Latest Extraction Wins)."""
        state_copy = state.model_copy(deep=True)

        if extraction_result.confidence >= self.confidence_threshold:
            updated_medical = update_medical_state_with_extraction(
                state_copy.medical_state, extraction_result.extracted_data
            )
            state_copy.medical_state = updated_medical
        else:
            logger.info(
                "Low extraction confidence (%f < %f). State update skipped.",
                extraction_result.confidence,
                self.confidence_threshold,
            )

        return state_copy

    def _node_validation(self, state: ConversationState) -> ConversationState:
        """Node for checking completeness, consistency, and red flags."""
        state_copy = state.model_copy(deep=True)
        # Leverage new state-aware validator from validation.py
        state_copy.validation_state = validate_medical_state(
            state_copy.medical_state, state_copy.dialogue_state.current_stage
        )
        return state_copy

    def _node_reasoning(
        self,
        state: ConversationState,
        extraction_result: ExtractionResult,
        user_accepted_review: Optional[bool] = None,
        explicit_emergency: bool = False,
        message: Optional[PatientMessage] = None,
    ) -> Tuple[ConversationState, ActionIntent, Optional[str]]:
        """Node for resolving routing and stage transitions."""
        return route_turn(
            state=state,
            last_extraction_confidence=extraction_result.confidence,
            confidence_threshold=self.confidence_threshold,
            is_correction=extraction_result.is_correction,
            is_off_topic=extraction_result.is_off_topic,
            user_accepted_review=user_accepted_review,
            explicit_emergency=explicit_emergency,
            message=message,
        )

    async def _node_response_generation(
        self,
        state: ConversationState,
        intent: ActionIntent,
        field_to_collect: Optional[str],
        message: Optional[PatientMessage] = None,
    ) -> Tuple[str, ConversationState]:
        """Node for formulating conversational responses based on reasoning output."""
        language = message.language if message else "en"
        return await self.response_generator.generate(
            state, intent, field_to_collect, language=language
        )
