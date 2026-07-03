from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from ..core.models import ConsultationSummary, DialogueStage, PatientMessage


class StartSessionRequest(BaseModel):
    """Request schema to initialize a new intake session."""

    patient_id: Optional[str] = Field(
        default=None, description="Optional external unique identifier for the patient."
    )
    initial_language: Optional[str] = Field(
        default="en", description="Preferred initial language code (e.g., 'en', 'hi')."
    )


class StartSessionResponse(BaseModel):
    """Response schema returned after successfully starting a session."""

    session_id: UUID = Field(
        description="Unique session identifier for the intake process."
    )
    initial_stage: DialogueStage = Field(
        description="The dialogue stage the conversation starts in (typically GREETING)."
    )
    greeting_text: str = Field(
        description="Initial greeting message to be played to the patient."
    )


class SendMessageRequest(BaseModel):
    """Request schema for sending a transcribed message from the patient."""

    session_id: UUID = Field(description="The active session identifier.")
    message: PatientMessage = Field(
        description="The patient's message payload including transcribed text and metadata."
    )
    explicit_emergency: bool = Field(
        default=False,
        description="True if patient triggers or states an emergency bailout verbally or via button.",
    )
    user_accepted_review: Optional[bool] = Field(
        default=None,
        description="True/False response if patient is verifying the summary in the REVIEW stage.",
    )


class SendMessageResponse(BaseModel):
    """Response schema returned after processing the patient's message."""

    session_id: UUID = Field(description="The active session identifier.")
    spoken_response: str = Field(
        description="Empathetic spoken response formulated for the patient."
    )
    current_stage: DialogueStage = Field(
        description="The stage the dialogue routing engine is currently in."
    )
    next_field_to_collect: Optional[str] = Field(
        default=None,
        description="Specifies which clinical data field is targeted next (if any).",
    )
    should_end_session: bool = Field(
        description="Flag indicating if the session is complete and call should terminate."
    )


class EndSessionRequest(BaseModel):
    """Request schema to explicitly terminate or finalize an intake session."""

    session_id: UUID = Field(description="The session identifier to terminate.")


class EndSessionResponse(BaseModel):
    """Response schema returning the final clinical output of the intake."""

    session_id: UUID = Field(description="The session identifier.")
    summary: Optional[ConsultationSummary] = Field(
        default=None,
        description="Final clinical summary for the attending physician.",
    )
    is_complete: bool = Field(
        description="Whether all core required medical information was successfully collected."
    )
    red_flags: List[str] = Field(
        default_factory=list,
        description="Critical warnings or emergency alerts identified during the intake.",
    )
