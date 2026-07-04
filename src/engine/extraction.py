"""Information Extraction Engine for the Pre-Visit AI Voice Intake Agent.

This module converts a patient's natural language utterance into strongly-typed
Pydantic clinical models by calling the configured LLM provider.

Strict responsibilities:
  - Build and send the extraction prompt.
  - Parse and validate the JSON response from the LLM.
  - Return a structured ExtractionResult.

This module MUST NOT:
  - Generate conversational responses.
  - Update or mutate ConversationState.
  - Perform routing, validation, or response generation.
"""

import json
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError

from ..core.exceptions import InvalidLLMResponseError
from ..llm.base import LLMClient
from ..core.models import (
    Allergy,
    ChiefComplaint,
    ConditionStatus,
    ConversationState,
    Gender,
    Lifestyle,
    MedicalCondition,
    Medication,
    PatientInfo,
    PatientMessage,
    Severity,
    Symptom,
)
from .prompts import EXTRACTION_PROMPT

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal schema models — only used within this module to validate raw LLM JSON
# ---------------------------------------------------------------------------


class _ExtractedPatientInfo(BaseModel):
    """Partial patient info that may be returned by the LLM."""

    name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[Gender] = None


class _ExtractedChiefComplaint(BaseModel):
    """Partial chief complaint that may be returned by the LLM."""

    complaint: Optional[str] = None
    location: Optional[str] = None
    duration: Optional[str] = None
    severity: Optional[Severity] = None
    confidence: Optional[float] = None


class _ExtractedSymptom(BaseModel):
    """A symptom entry as extracted by the LLM."""

    name: str
    present: bool
    duration: Optional[str] = None
    severity: Optional[Severity] = None
    confidence: Optional[float] = None


class _ExtractedCondition(BaseModel):
    """A past medical condition entry as extracted by the LLM."""

    condition: str
    status: ConditionStatus
    confidence: Optional[float] = None


class _ExtractedMedication(BaseModel):
    """A medication entry as extracted by the LLM."""

    name: str
    dosage: Optional[str] = None
    confidence: Optional[float] = None


class _ExtractedAllergy(BaseModel):
    """An allergy entry as extracted by the LLM."""

    allergen: str
    severity: Optional[Severity] = None
    confidence: Optional[float] = None


class _ExtractedLifestyle(BaseModel):
    """Lifestyle data as extracted by the LLM."""

    smoking: Optional[bool] = None
    alcohol: Optional[bool] = None
    occupation: Optional[str] = None


class _ExtractedData(BaseModel):
    """All clinical fields that the LLM may return inside `extracted_data`."""

    patient_info: Optional[_ExtractedPatientInfo] = None
    chief_complaint: Optional[_ExtractedChiefComplaint] = None
    symptoms: Optional[List[_ExtractedSymptom]] = Field(default_factory=list)
    past_history: Optional[List[_ExtractedCondition]] = Field(default_factory=list)
    medications: Optional[List[_ExtractedMedication]] = Field(default_factory=list)
    allergies: Optional[List[_ExtractedAllergy]] = Field(default_factory=list)
    lifestyle: Optional[_ExtractedLifestyle] = None


class _LLMJsonResponse(BaseModel):
    """Top-level schema expected from the Gemini extraction response."""

    extracted_data: _ExtractedData
    is_correction: bool = False
    is_off_topic: bool = False
    user_confirmed_review: Optional[bool] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Public output model
# ---------------------------------------------------------------------------


class ExtractionResult(BaseModel):
    """Structured output returned by ExtractionEngine.extract().

    Contains all clinical fields parsed from the patient's utterance, plus
    metadata flags. Does NOT contain or modify ConversationState.

    This object is passed to ``reasoning.update_medical_state_with_extraction``
    by the graph orchestrator.
    """

    # Strongly-typed extracted clinical entities
    patient_info: Optional[PatientInfo] = Field(
        default=None, description="Extracted patient demographic information."
    )
    chief_complaint: Optional[ChiefComplaint] = Field(
        default=None, description="Extracted chief complaint."
    )
    symptoms: List[Symptom] = Field(
        default_factory=list, description="List of extracted symptoms."
    )
    past_history: List[MedicalCondition] = Field(
        default_factory=list, description="List of extracted past medical conditions."
    )
    medications: List[Medication] = Field(
        default_factory=list, description="List of extracted medications."
    )
    allergies: List[Allergy] = Field(
        default_factory=list, description="List of extracted allergies."
    )
    lifestyle: Optional[Lifestyle] = Field(
        default=None, description="Extracted lifestyle data."
    )

    # Metadata flags
    is_correction: bool = Field(
        default=False,
        description="True if the patient corrected a previously stated detail.",
    )
    is_off_topic: bool = Field(
        default=False,
        description="True if the patient's message was irrelevant to the intake.",
    )
    user_confirmed_review: Optional[bool] = Field(
        default=None,
        description="If the conversation is in the REVIEW stage, this is true if the patient confirmed the summary, false if they denied it, or null if ambiguous.",
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="LLM confidence in the quality of the extraction (0.0–1.0).",
    )

    # Raw dict form for backward compatibility with reasoning.update_medical_state_with_extraction
    @property
    def extracted_data(self) -> Dict[str, Any]:
        """Return a plain dict representation of the extracted clinical data.

        This convenience property allows ExtractionResult to be passed directly
        to ``update_medical_state_with_extraction`` without changing its signature.
        """
        data: Dict[str, Any] = {}
        if self.patient_info is not None:
            data["patient_info"] = self.patient_info.model_dump(exclude_none=True)
        if self.chief_complaint is not None:
            data["chief_complaint"] = self.chief_complaint.model_dump(exclude_none=True)
        if self.symptoms:
            data["symptoms"] = [s.model_dump(exclude_none=True) for s in self.symptoms]
        if self.past_history:
            data["past_history"] = [
                c.model_dump(exclude_none=True) for c in self.past_history
            ]
        if self.medications:
            data["medications"] = [
                m.model_dump(exclude_none=True) for m in self.medications
            ]
        if self.allergies:
            data["allergies"] = [
                a.model_dump(exclude_none=True) for a in self.allergies
            ]
        if self.lifestyle is not None:
            data["lifestyle"] = self.lifestyle.model_dump(exclude_none=True)
        return data


# ---------------------------------------------------------------------------
# ExtractionEngine
# ---------------------------------------------------------------------------


class ExtractionEngine:
    """Converts a PatientMessage into a validated ExtractionResult.

    This engine is stateless: it holds only the injected ``LLMClient`` and the
    model name. All session state lives in ConversationState, which is read but
    never mutated here.

    Example usage::

        llm = LLMFactory.create(settings)
        engine = ExtractionEngine(llm=llm)
        result = await engine.extract(message=msg, conversation_state=state)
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

    async def extract(
        self,
        message: PatientMessage,
        conversation_state: ConversationState,
    ) -> ExtractionResult:
        """Extract structured clinical data from a patient utterance.

        Pipeline:
            1. Render the extraction prompt with current state and message.
            2. Call Gemini and receive the raw text response.
            3. Strip any markdown fences the model may have added.
            4. Parse the cleaned text as JSON.
            5. Validate the JSON against ``_LLMJsonResponse``.
            6. Map validated data into strongly-typed Pydantic models.
            7. Return a clean ``ExtractionResult``.

        Args:
            message: The transcribed patient utterance with ASR metadata.
            conversation_state: The current read-only ConversationState.

        Returns:
            An ``ExtractionResult`` containing all extracted clinical entities.

        Raises:
            InvalidLLMResponseError: If Gemini times out, returns empty output,
                returns malformed JSON, returns markdown-only content, or returns
                a payload that does not conform to the expected schema.
        """
        prompt = self._render_prompt(message, conversation_state)
        raw = await self._call_llm(prompt)
        cleaned = self._strip_markdown_fences(raw)
        parsed = self._parse_json(cleaned, raw)
        validated = self._validate_schema(parsed, raw)
        return self._build_result(validated)

    # ------------------------------------------------------------------
    # Private pipeline steps
    # ------------------------------------------------------------------

    def _render_prompt(
        self,
        message: PatientMessage,
        conversation_state: ConversationState,
    ) -> str:
        """Render the extraction prompt by substituting template placeholders.

        Args:
            message: The incoming patient message.
            conversation_state: The current conversation state, serialised as JSON.

        Returns:
            A fully-formatted prompt string ready for the LLM.
        """
        return EXTRACTION_PROMPT.format(
            conversation_state=conversation_state.model_dump_json(indent=2),
            patient_message=message.model_dump_json(indent=2),
        )

    async def _call_llm(self, prompt: str) -> str:
        """Send the prompt to the configured LLM and return the raw text content.

        Args:
            prompt: The fully-rendered extraction prompt.

        Returns:
            The raw string content of the LLM response.

        Raises:
            InvalidLLMResponseError: If the API call fails or the response is
                empty/None.
        """
        try:
            raw: str = await self._llm.generate(
                prompt=prompt,
                response_schema=_LLMJsonResponse,
                temperature=0.0,  # Deterministic extraction
            )
        except Exception as exc:
            logger.error("LLM API call failed: %s", exc, exc_info=True)
            raise InvalidLLMResponseError(f"Gemini API call failed: {exc}") from exc

        if not raw.strip():
            logger.error(
                "LLM returned an empty response. prompt_snippet=%r", prompt[:200]
            )
            raise InvalidLLMResponseError(
                "LLM returned an empty response. Cannot extract clinical data."
            )

        logger.debug("LLM raw extraction response (len=%d): %r", len(raw), raw[:500])
        return raw

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        """Remove optional ```json ... ``` fences that some models may add.

        Args:
            text: Raw LLM output, potentially wrapped in markdown fences.

        Returns:
            The inner content with fences removed, or the original text unchanged.
        """
        stripped = text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            # Drop the opening ``` or ```json line
            inner = lines[1:] if len(lines) > 1 else lines
            # Drop the closing ``` line
            if inner and inner[-1].strip() == "```":
                inner = inner[:-1]
            stripped = "\n".join(inner)
        return stripped.strip()

    @staticmethod
    def _parse_json(cleaned: str, raw: str) -> Dict[str, Any]:
        """Deserialise the cleaned string to a Python dict.

        Args:
            cleaned: The LLM response with markdown fences stripped.
            raw: The original unstripped response (used for error logging).

        Returns:
            A Python dict parsed from the JSON string.

        Raises:
            InvalidLLMResponseError: If the string is not valid JSON.
        """
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error(
                "Failed to parse llm response as JSON. error=%s raw=%r",
                exc,
                raw[:500],
            )
            raise InvalidLLMResponseError(
                f"LLM returned invalid JSON: {exc}. "
                f"Raw response (truncated): {raw[:200]!r}"
            ) from exc

    @staticmethod
    def _validate_schema(data: Dict[str, Any], raw: str) -> _LLMJsonResponse:
        """Validate the parsed dict against the expected ``_LLMJsonResponse`` schema.

        Args:
            data: The Python dict parsed from the LLM response.
            raw: The original raw response string (used for error logging).

        Returns:
            A validated ``_LLMJsonResponse`` instance.

        Raises:
            InvalidLLMResponseError: If the dict does not satisfy the schema.
        """
        try:
            return _LLMJsonResponse.model_validate(
                data
            )  # Validates using predefined Pydantic Schema
        except ValidationError as exc:
            logger.error(
                "LLM JSON failed schema validation. error=%s raw=%r",
                exc,
                raw[:500],
            )
            raise InvalidLLMResponseError(
                f"Gemini JSON did not match expected schema: {exc}"
            ) from exc

    @staticmethod
    def _build_result(parsed: _LLMJsonResponse) -> ExtractionResult:
        """Convert the validated LLM response into a strongly-typed ExtractionResult.

        Each optional field in ``_ExtractedData`` is mapped to its corresponding
        canonical Pydantic model from ``src.core.models``. Fields that the LLM
        left null or omitted remain ``None`` / empty list.

        Args:
            parsed: The validated ``_LLMJsonResponse``.

        Returns:
            A fully populated ``ExtractionResult``.
        """
        d = parsed.extracted_data

        # --- patient_info ---
        patient_info: Optional[PatientInfo] = None
        if d.patient_info is not None:
            pi = d.patient_info
            if any(v is not None for v in (pi.name, pi.age, pi.gender)):
                patient_info = PatientInfo(
                    name=pi.name,
                    age=pi.age,
                    gender=pi.gender,
                )

        # --- chief_complaint ---
        chief_complaint: Optional[ChiefComplaint] = None
        if d.chief_complaint is not None:
            cc = d.chief_complaint
            if cc.complaint:
                chief_complaint = ChiefComplaint(
                    complaint=cc.complaint,
                    location=cc.location,
                    duration=cc.duration,
                    severity=cc.severity,
                    confidence=cc.confidence,
                )

        # --- symptoms ---
        symptoms: List[Symptom] = [
            Symptom(
                name=s.name,
                present=s.present,
                duration=s.duration,
                severity=s.severity,
                confidence=s.confidence,
            )
            for s in (d.symptoms or [])
        ]

        # --- past_history ---
        past_history: List[MedicalCondition] = [
            MedicalCondition(
                condition=c.condition,
                status=c.status,
                confidence=c.confidence,
            )
            for c in (d.past_history or [])
        ]

        # --- medications ---
        medications: List[Medication] = [
            Medication(
                name=m.name,
                dosage=m.dosage,
                confidence=m.confidence,
            )
            for m in (d.medications or [])
        ]

        # --- allergies ---
        allergies: List[Allergy] = [
            Allergy(
                allergen=a.allergen,
                severity=a.severity,
                confidence=a.confidence,
            )
            for a in (d.allergies or [])
        ]

        # --- lifestyle ---
        lifestyle: Optional[Lifestyle] = None
        if d.lifestyle is not None:
            lf = d.lifestyle
            if any(v is not None for v in (lf.smoking, lf.alcohol, lf.occupation)):
                lifestyle = Lifestyle(
                    smoking=lf.smoking,
                    alcohol=lf.alcohol,
                    occupation=lf.occupation,
                )

        return ExtractionResult(
            patient_info=patient_info,
            chief_complaint=chief_complaint,
            symptoms=symptoms,
            past_history=past_history,
            medications=medications,
            allergies=allergies,
            lifestyle=lifestyle,
            is_correction=parsed.is_correction,
            is_off_topic=parsed.is_off_topic,
            user_confirmed_review=parsed.user_confirmed_review,
            confidence=parsed.confidence,
        )
