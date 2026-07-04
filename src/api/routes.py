from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from .dependencies import get_conversation_store, get_dialogue_graph
from .schemas import (
    EndSessionRequest,
    EndSessionResponse,
    SendMessageRequest,
    SendMessageResponse,
    StartSessionRequest,
    StartSessionResponse,
)
from ..core.models import ConsultationSummary, ConversationState, DialogueStage
from ..engine.graph import DialogueGraph
from ..services.conversation_store import ConversationStore

router = APIRouter(prefix="/api/v1")


@router.post(
    "/session/start",
    response_model=StartSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_session(
    request: StartSessionRequest,
    store: ConversationStore = Depends(get_conversation_store),
) -> StartSessionResponse:
    """Initializes a new clinical intake session."""
    session_id = uuid4()
    state = ConversationState(session_id=session_id)

    if request.patient_id:
        state.medical_state.patient_info.patient_id = request.patient_id

    store.create(state)

    greeting_text = (
        "Hello, I am your pre-visit intake assistant. "
        "I'll ask you a few questions to prepare your chart for the physician. "
        "To start, could you please tell me your name?"
    )

    return StartSessionResponse(
        session_id=session_id,
        initial_stage=DialogueStage.GREETING,
        greeting_text=greeting_text,
    )


@router.post(
    "/session/message",
    response_model=SendMessageResponse,
    status_code=status.HTTP_200_OK,
)
async def send_message(
    request: SendMessageRequest,
    store: ConversationStore = Depends(get_conversation_store),
    graph: DialogueGraph = Depends(get_dialogue_graph),
) -> SendMessageResponse:
    """Processes a patient utterance, updates state, and returns the next response."""
    state = store.retrieve(request.session_id)
    if not state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session with ID {request.session_id} not found.",
        )

    # Execute graph turn orchestration
    new_state, intent, field, spoken_response = await graph.execute_turn(
        message=request.message,
        state=state,
        user_accepted_review=request.user_accepted_review,
        explicit_emergency=request.explicit_emergency,
    )

    # Save state update back to store
    store.update(new_state)

    should_end = new_state.dialogue_state.completed or (
        new_state.dialogue_state.current_stage == DialogueStage.COMPLETED
    )

    return SendMessageResponse(
        session_id=request.session_id,
        spoken_response=spoken_response,
        current_stage=new_state.dialogue_state.current_stage,
        next_field_to_collect=field,
        should_end_session=should_end,
    )


@router.post(
    "/session/end",
    response_model=EndSessionResponse,
    status_code=status.HTTP_200_OK,
)
def end_session(
    request: EndSessionRequest,
    store: ConversationStore = Depends(get_conversation_store),
) -> EndSessionResponse:
    """Finalizes the intake session, generates summary, and deletes the session."""
    state = store.retrieve(request.session_id)
    if not state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session with ID {request.session_id} not found.",
        )

    medical = state.medical_state
    # Deterministic generation of ConsultationSummary from MedicalState
    summary = ConsultationSummary(
        chief_complaint=(
            medical.chief_complaint.complaint
            if medical.chief_complaint
            else "Not reported"
        ),
        symptoms=[s.name for s in medical.symptoms if s.present],
        past_history=[c.condition for c in medical.past_history],
        medications=[m.name for m in medical.medications],
        allergies=[a.allergen for a in medical.allergies],
        summary=f"Clinical intake session ended for patient {medical.patient_info.name or 'Not reported'}.",
    )

    # Delete session state from store
    store.delete(request.session_id)

    return EndSessionResponse(
        session_id=request.session_id,
        summary=summary,
        is_complete=state.validation_state.is_complete,
        red_flags=state.validation_state.red_flags,
    )


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
)
def health_check() -> dict:
    """Returns the API health status."""
    return {"status": "healthy"}
