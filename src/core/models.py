from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# --- 1. Enums ---


class Gender(str, Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class Severity(str, Enum):
    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    CRITICAL = "CRITICAL"


class ConditionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
    UNKNOWN = "UNKNOWN"


class DialogueStage(str, Enum):
    GREETING = "GREETING"
    CHIEF_COMPLAINT = "CHIEF_COMPLAINT"
    HISTORY = "HISTORY"
    SYMPTOMS = "SYMPTOMS"
    MEDICATIONS = "MEDICATIONS"
    ALLERGIES = "ALLERGIES"
    LIFESTYLE = "LIFESTYLE"
    REVIEW = "REVIEW"
    COMPLETED = "COMPLETED"


# --- 2. IO & Messaging Models ---


class PatientMessage(BaseModel):
    text: str = Field(description="Transcribed text from the user")
    timestamp: datetime = Field(description="Time of utterance")
    language: str = Field(description="Detected language code")
    confidence: Optional[float] = Field(
        default=None, description="ASR (Speech-to-Text) confidence"
    )


class Question(BaseModel):
    text: str = Field(description="The actual question to ask the patient")
    stage: DialogueStage = Field(description="The stage this question belongs to")
    expected_answer: Optional[str] = Field(
        default=None, description="Hint on what data this question is trying to extract"
    )


class AgentResponse(BaseModel):
    text: str = Field(description="Text to be synthesized to speech")
    should_end_session: bool = Field(description="Flag to terminate the call")
    next_stage: DialogueStage = Field(
        description="The stage the conversation is moving to"
    )


# --- 3. Clinical Entities ---


class PatientInfo(BaseModel):
    patient_id: Optional[str] = Field(default=None)
    name: Optional[str] = Field(
        default=None
    )  # Made optional for initial state creation
    age: Optional[int] = Field(default=None)
    gender: Optional[Gender] = Field(
        default=None
    )  # Made optional for initial state creation


class ChiefComplaint(BaseModel):
    complaint: str
    location: Optional[str] = Field(default=None)
    duration: Optional[str] = Field(default=None)
    severity: Optional[Severity] = Field(default=None)
    confidence: Optional[float] = Field(default=None)


class Symptom(BaseModel):
    name: str
    present: bool
    duration: Optional[str] = Field(default=None)
    severity: Optional[Severity] = Field(default=None)
    confidence: Optional[float] = Field(default=None)


class MedicalCondition(BaseModel):
    condition: str
    status: ConditionStatus
    confidence: Optional[float] = Field(default=None)


class Medication(BaseModel):
    name: str
    dosage: Optional[str] = Field(default=None)
    confidence: Optional[float] = Field(default=None)


class Allergy(BaseModel):
    allergen: str
    severity: Optional[Severity] = Field(default=None)
    confidence: Optional[float] = Field(default=None)


class Lifestyle(BaseModel):
    smoking: Optional[bool] = Field(default=None)
    alcohol: Optional[bool] = Field(default=None)
    occupation: Optional[str] = Field(default=None)


# --- 4. State Management Models ---


class MedicalState(BaseModel):
    # Optional defaults added to allow empty instantiation at the start of a session
    patient_info: Optional[PatientInfo] = Field(
        default_factory=PatientInfo, description="Patient demographics"
    )
    chief_complaint: Optional[ChiefComplaint] = Field(
        default=None, description="Primary reason for consultation"
    )
    symptoms: List[Symptom] = Field(
        default_factory=list, description="Reported symptoms"
    )
    past_history: List[MedicalCondition] = Field(
        default_factory=list, description="Past illnesses"
    )
    medications: List[Medication] = Field(
        default_factory=list, description="Current medications"
    )
    allergies: List[Allergy] = Field(
        default_factory=list, description="Known allergies"
    )
    lifestyle: Optional[Lifestyle] = Field(
        default=None, description="Core lifestyle habits"
    )


class ValidationState(BaseModel):
    is_complete: bool = Field(
        default=False, description="Whether all required MVP fields are collected"
    )
    missing_fields: List[str] = Field(
        default_factory=list, description="Required fields that have not been collected"
    )
    red_flags: List[str] = Field(
        default_factory=list, description="Critical clinical alerts (e.g., chest pain)"
    )


class DialogueState(BaseModel):
    current_stage: DialogueStage = Field(
        default=DialogueStage.GREETING, description="Current phase of the intake"
    )
    current_question: Optional[str] = Field(
        default=None, description="The active question being asked"
    )
    clarification_count: int = Field(
        default=0, description="Number of re-prompts for current stage"
    )
    completed: bool = Field(default=False, description="Whether the intake is finished")


class ConversationState(BaseModel):
    session_id: UUID = Field(description="Unique consultation identifier")
    medical_state: MedicalState = Field(
        default_factory=MedicalState,
        description="Structured patient medical information",
    )
    dialogue_state: DialogueState = Field(
        default_factory=DialogueState, description="Current conversation progress"
    )
    validation_state: ValidationState = Field(
        default_factory=ValidationState,
        description="Completion status and critical alerts",
    )


# --- 5. Output Models ---


class ConsultationSummary(BaseModel):
    chief_complaint: str = Field(description="Synthesized primary issue")
    symptoms: List[str] = Field(default_factory=list, description="Core symptoms")
    past_history: List[str] = Field(
        default_factory=list, description="Relevant past conditions"
    )
    medications: List[str] = Field(
        default_factory=list, description="Current medications list"
    )
    allergies: List[str] = Field(
        default_factory=list, description="Highlighted allergies"
    )
    summary: Optional[str] = Field(
        default=None, description="Brief narrative synthesis"
    )
