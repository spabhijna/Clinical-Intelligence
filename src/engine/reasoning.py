from enum import Enum
from typing import List, Optional, Tuple

from src.core.models import (
    Allergy,
    ChiefComplaint,
    ConversationState,
    DialogueStage,
    DialogueState,
    Gender,
    Lifestyle,
    MedicalCondition,
    MedicalState,
    Medication,
    PatientInfo,
    PatientMessage,
    Severity,
    Symptom,
    ValidationState,
)


class ActionIntent(str, Enum):
    CLARIFY_INPUT = "CLARIFY_INPUT"
    ASK_MISSING_FIELD = "ASK_MISSING_FIELD"
    CLARIFY_CONTRADICTION = "CLARIFY_CONTRADICTION"
    ACKNOWLEDGE_UPDATE = "ACKNOWLEDGE_UPDATE"
    STORE_AND_REDIRECT = "STORE_AND_REDIRECT"
    INFORM_SAFEGUARD = "INFORM_SAFEGUARD"
    TRANSITION_STAGE = "TRANSITION_STAGE"
    INITIATE_REVIEW = "INITIATE_REVIEW"
    END_SESSION = "END_SESSION"


STAGE_PROGRESSION = [
    DialogueStage.GREETING,
    DialogueStage.CHIEF_COMPLAINT,
    DialogueStage.SYMPTOMS,
    DialogueStage.HISTORY,
    DialogueStage.MEDICATIONS,
    DialogueStage.ALLERGIES,
    DialogueStage.LIFESTYLE,
    DialogueStage.REVIEW,
    DialogueStage.COMPLETED,
]


def detect_contradiction(medical_state: MedicalState) -> Optional[str]:
    """Detects deterministic contradictions in the medical state."""
    # 1. Contradiction: Age under 16 but has occupation
    if (
        medical_state.patient_info.age is not None
        and medical_state.patient_info.age < 16
        and medical_state.lifestyle is not None
        and medical_state.lifestyle.occupation
    ):
        return f"Age is {medical_state.patient_info.age} but occupation '{medical_state.lifestyle.occupation}' is listed."

    return None


def validate_medical_state(medical_state: MedicalState) -> ValidationState:
    """Validates the current medical state for completeness, red flags, and consistency."""
    missing_fields: List[str] = []
    red_flags_set = set()  # Use a set to prevent duplicate flags across turns

    # 1. Check missing required fields
    if not medical_state.patient_info or not medical_state.patient_info.name:
        missing_fields.append("patient_info.name")
    if not medical_state.patient_info or medical_state.patient_info.age is None:
        missing_fields.append("patient_info.age")
    if not medical_state.patient_info or not medical_state.patient_info.gender:
        missing_fields.append("patient_info.gender")
    if not medical_state.chief_complaint or not medical_state.chief_complaint.complaint:
        missing_fields.append("chief_complaint.complaint")

    # 2. Check for Red Flags in chief complaint and symptoms
    complaint_lower = (
        medical_state.chief_complaint.complaint.lower()
        if (medical_state.chief_complaint and medical_state.chief_complaint.complaint)
        else ""
    )
    red_flag_keywords = [
        "chest pain",
        "severe bleeding",
        "difficulty breathing",
        "shortness of breath",
        "heart attack",
        "stroke",
        "unconscious",
        "seizure",
    ]

    for kw in red_flag_keywords:
        if kw in complaint_lower:
            red_flags_set.add(f"Red flag keyword '{kw}' detected in chief complaint")

    for symptom in medical_state.symptoms:
        if symptom.present:
            if symptom.severity == Severity.CRITICAL:
                red_flags_set.add(f"Critical symptom severity for '{symptom.name}'")
            symptom_name_lower = symptom.name.lower() if symptom.name else ""
            for kw in red_flag_keywords:
                if kw in symptom_name_lower:
                    red_flags_set.add(f"Red flag symptom '{symptom.name}' detected")

    is_complete = len(missing_fields) == 0

    return ValidationState(
        is_complete=is_complete,
        missing_fields=missing_fields,
        red_flags=list(red_flags_set),
    )


def get_stage_fields_to_collect(
    stage: DialogueStage, medical_state: MedicalState
) -> List[str]:
    """Returns the list of fields in the given stage that still need to be collected."""
    fields: List[str] = []
    if stage == DialogueStage.GREETING:
        if not medical_state.patient_info.name:
            fields.append("patient_info.name")
        if not medical_state.patient_info.gender:
            fields.append("patient_info.gender")
    elif stage == DialogueStage.CHIEF_COMPLAINT:
        if (
            not medical_state.chief_complaint
            or not medical_state.chief_complaint.complaint
        ):
            fields.append("chief_complaint.complaint")
    elif stage == DialogueStage.SYMPTOMS:
        if len(medical_state.symptoms) == 0:
            fields.append("symptoms")
    elif stage == DialogueStage.HISTORY:
        if len(medical_state.past_history) == 0:
            fields.append("past_history")
    elif stage == DialogueStage.MEDICATIONS:
        if len(medical_state.medications) == 0:
            fields.append("medications")
    elif stage == DialogueStage.ALLERGIES:
        if len(medical_state.allergies) == 0:
            fields.append("allergies")
    elif stage == DialogueStage.LIFESTYLE:
        if medical_state.lifestyle is None:
            fields.append("lifestyle")
        else:
            if (
                medical_state.lifestyle.smoking is None
                and medical_state.lifestyle.alcohol is None
                and medical_state.lifestyle.occupation is None
            ):
                fields.append("lifestyle")
    return fields


def is_stage_complete(stage: DialogueStage, medical_state: MedicalState) -> bool:
    """Helper to determine if a stage is complete based purely on the data."""
    if stage == DialogueStage.REVIEW:
        return False
    if stage == DialogueStage.COMPLETED:
        return True
    return len(get_stage_fields_to_collect(stage, medical_state)) == 0


# ---------------------------------------------------------------------------
# Review-confirmation detection
# ---------------------------------------------------------------------------

_AFFIRMATIVE_WORDS = {
    # English
    "yes", "yeah", "yep", "yup", "sure", "correct", "right", "true",
    "ok", "okay", "fine", "good", "great", "perfect", "confirmed",
    "that's right", "thats right", "looks good", "looks correct",
    "sounds good", "all good", "that is correct", "that is right",
    "absolutely", "affirmative", "proceed", "done", "finish", "complete",
    "confirm", "confirmed", "submit",
    # Kannada
    "ಹೌದು", "ಸರಿ", "ಓಕೆ", "ಆಗಲಿ", "haudu", "sari", "aagali", "ok",
    # Hindi / Hinglish
    "हां", "हाँ", "सही", "जी", "हाँजी", "haan", "sahi", "ji", "haanji"
}

_NEGATIVE_WORDS = {
    # English
    "no", "nope", "nah", "wrong", "incorrect", "not right", "mistake",
    "error", "change", "update", "fix", "correct it", "that's wrong",
    "thats wrong", "not correct",
    # Kannada
    "ಇಲ್ಲ", "ತಪ್ಪು", "ಬೇಡ", "illa", "tappu", "beda",
    # Hindi / Hinglish
    "नहीं", "ना", "गलत", "nahi", "na", "galat"
}


def _detect_review_response(text: str) -> Optional[bool]:
    """Return True if the text is affirmative, False if negative, None if ambiguous.

    Used when the agent is in REVIEW stage and user_accepted_review was not
    explicitly set by the caller (i.e. the voice path).
    """
    lower = text.strip().lower()

    # Check negative first so "not correct" wins over "correct"
    for phrase in _NEGATIVE_WORDS:
        if phrase in lower:
            return False

    for phrase in _AFFIRMATIVE_WORDS:
        if phrase in lower:
            return True

    return None


def is_stage_processed(
    stage: DialogueStage, dialogue_state: DialogueState, medical_state: MedicalState
) -> bool:
    """Checks if a stage is processed (either complete by data or asked and answered)."""
    # 1. If complete by data, it is processed
    if is_stage_complete(stage, medical_state):
        return True

    # 2. For stages with required fields, they must be complete by data
    if stage in (DialogueStage.GREETING, DialogueStage.CHIEF_COMPLAINT):
        return False

    # 3. For optional stages, if we are in that stage and have asked a question, it is processed
    if (
        dialogue_state.current_stage == stage
        and dialogue_state.current_question is not None
    ):
        return True

    return False


def find_next_incomplete_stage(
    current_stage: DialogueStage,
    dialogue_state: DialogueState,
    medical_state: MedicalState,
) -> DialogueStage:
    """Finds the next incomplete/unprocessed stage in the progression."""
    try:
        current_idx = STAGE_PROGRESSION.index(current_stage)
    except ValueError:
        current_idx = 0

    for stage in STAGE_PROGRESSION[current_idx:]:
        if not is_stage_processed(stage, dialogue_state, medical_state):
            return stage

    return DialogueStage.REVIEW


def update_medical_state_with_extraction(
    medical_state: MedicalState, extracted_data: dict
) -> MedicalState:
    """Updates MedicalState using the 'Latest Extraction Wins' rule."""
    state_copy = medical_state.model_copy(deep=True)

    # 1. Update patient_info
    if "patient_info" in extracted_data and extracted_data["patient_info"]:
        info_data = extracted_data["patient_info"]
        if isinstance(info_data, dict):
            for key, val in info_data.items():
                if val is not None:
                    setattr(state_copy.patient_info, key, val)
        elif isinstance(info_data, PatientInfo):
            state_copy.patient_info = info_data.model_copy(deep=True)

    # 2. Update chief_complaint
    if "chief_complaint" in extracted_data and extracted_data["chief_complaint"]:
        complaint_data = extracted_data["chief_complaint"]
        if state_copy.chief_complaint is None:
            state_copy.chief_complaint = ChiefComplaint(complaint="")

        if isinstance(complaint_data, dict):
            for key, val in complaint_data.items():
                if val is not None:
                    setattr(state_copy.chief_complaint, key, val)
        elif isinstance(complaint_data, ChiefComplaint):
            state_copy.chief_complaint = complaint_data.model_copy(deep=True)

    # 3. Update symptoms (List[Symptom], key: name)
    if "symptoms" in extracted_data and extracted_data["symptoms"] is not None:
        extracted_symptoms = extracted_data["symptoms"]
        new_symptoms = []
        for s in extracted_symptoms:
            if isinstance(s, dict):
                new_symptoms.append(Symptom(**s))
            elif isinstance(s, Symptom):
                new_symptoms.append(s.model_copy(deep=True))

        symptom_map = {getattr(s, "name", "").lower(): s for s in state_copy.symptoms}
        for ns in new_symptoms:
            symptom_map[getattr(ns, "name", "").lower()] = ns
        state_copy.symptoms = list(symptom_map.values())

    # 4. Update past_history (List[MedicalCondition], key: condition)
    if "past_history" in extracted_data and extracted_data["past_history"] is not None:
        extracted_conditions = extracted_data["past_history"]
        new_conditions = []
        for c in extracted_conditions:
            if isinstance(c, dict):
                new_conditions.append(MedicalCondition(**c))
            elif isinstance(c, MedicalCondition):
                new_conditions.append(c.model_copy(deep=True))

        condition_map = {
            getattr(c, "condition", "").lower(): c for c in state_copy.past_history
        }
        for nc in new_conditions:
            condition_map[getattr(nc, "condition", "").lower()] = nc
        state_copy.past_history = list(condition_map.values())

    # 5. Update medications (List[Medication], key: name)
    if "medications" in extracted_data and extracted_data["medications"] is not None:
        extracted_meds = extracted_data["medications"]
        new_meds = []
        for m in extracted_meds:
            if isinstance(m, dict):
                new_meds.append(Medication(**m))
            elif isinstance(m, Medication):
                new_meds.append(m.model_copy(deep=True))

        med_map = {getattr(m, "name", "").lower(): m for m in state_copy.medications}
        for nm in new_meds:
            med_map[getattr(nm, "name", "").lower()] = nm
        state_copy.medications = list(med_map.values())

    # 6. Update allergies (List[Allergy], key: allergen)
    if "allergies" in extracted_data and extracted_data["allergies"] is not None:
        extracted_allergies = extracted_data["allergies"]
        new_allergies = []
        for a in extracted_allergies:
            if isinstance(a, dict):
                new_allergies.append(Allergy(**a))
            elif isinstance(a, Allergy):
                new_allergies.append(a.model_copy(deep=True))

        allergy_map = {
            getattr(a, "allergen", "").lower(): a for a in state_copy.allergies
        }
        for na in new_allergies:
            allergy_map[getattr(na, "allergen", "").lower()] = na
        state_copy.allergies = list(allergy_map.values())

    # 7. Update lifestyle (Lifestyle)
    if "lifestyle" in extracted_data and extracted_data["lifestyle"]:
        lifestyle_data = extracted_data["lifestyle"]
        if state_copy.lifestyle is None:
            state_copy.lifestyle = Lifestyle()

        if isinstance(lifestyle_data, dict):
            for key, val in lifestyle_data.items():
                if val is not None:
                    setattr(state_copy.lifestyle, key, val)
        elif isinstance(lifestyle_data, Lifestyle):
            state_copy.lifestyle = lifestyle_data.model_copy(deep=True)

    return state_copy


def route_turn(
    state: ConversationState,
    last_extraction_confidence: float = 1.0,
    confidence_threshold: float = 0.7,
    is_correction: bool = False,
    is_off_topic: bool = False,
    user_accepted_review: Optional[bool] = None,
    explicit_emergency: bool = False,
    message: Optional[PatientMessage] = None,
) -> Tuple[ConversationState, ActionIntent, Optional[str]]:
    """Determines the next dialogue stage and routing action intent based on the conversation state."""
    state_copy = state.model_copy(deep=True)
    dialogue = state_copy.dialogue_state
    medical = state_copy.medical_state

    # 1. Emergency Bailout Check
    if explicit_emergency:
        dialogue.current_stage = DialogueStage.COMPLETED
        dialogue.completed = True
        dialogue.current_question = None
        state_copy.validation_state = validate_medical_state(medical)
        return state_copy, ActionIntent.END_SESSION, None

    # 2. Confidence/Clarification Check
    if last_extraction_confidence < confidence_threshold:
        dialogue.clarification_count += 1
        if dialogue.clarification_count >= 3:
            # Max attempts reached. Skip current field, marking it UNKNOWN if required.
            current_fields = get_stage_fields_to_collect(
                dialogue.current_stage, medical
            )
            if current_fields:
                field_to_skip = current_fields[0]
                if field_to_skip == "patient_info.name":
                    medical.patient_info.name = "UNKNOWN"
                elif field_to_skip == "patient_info.gender":
                    medical.patient_info.gender = Gender.UNKNOWN
                elif field_to_skip == "chief_complaint.complaint":
                    if medical.chief_complaint is None:
                        medical.chief_complaint = ChiefComplaint(complaint="UNKNOWN")
                    else:
                        medical.chief_complaint.complaint = "UNKNOWN"

            dialogue.clarification_count = 0
            next_stage = find_next_incomplete_stage(
                dialogue.current_stage, dialogue, medical
            )
            dialogue.current_stage = next_stage

            state_copy.validation_state = validate_medical_state(medical)

            if next_stage == DialogueStage.REVIEW:
                dialogue.current_question = "review"
                return state_copy, ActionIntent.INITIATE_REVIEW, None
            elif next_stage == DialogueStage.COMPLETED:
                dialogue.completed = True
                dialogue.current_question = None
                return state_copy, ActionIntent.END_SESSION, None
            else:
                next_fields = get_stage_fields_to_collect(next_stage, medical)
                next_field = next_fields[0] if next_fields else None
                dialogue.current_question = next_field
                return state_copy, ActionIntent.TRANSITION_STAGE, next_field
        else:
            state_copy.validation_state = validate_medical_state(medical)
            return state_copy, ActionIntent.CLARIFY_INPUT, dialogue.current_question

    # 3. Off-Topic Check
    if is_off_topic:
        state_copy.validation_state = validate_medical_state(medical)
        return state_copy, ActionIntent.STORE_AND_REDIRECT, dialogue.current_question

    # 4. Update validation state
    state_copy.validation_state = validate_medical_state(medical)
    validation = state_copy.validation_state

    # 5. Contradiction Check
    contradiction = detect_contradiction(medical)
    if contradiction:
        return state_copy, ActionIntent.CLARIFY_CONTRADICTION, dialogue.current_question

    # 6. Safety and Correction Routing (Highest Priority)
    if is_correction:
        if dialogue.current_stage == DialogueStage.REVIEW:
             # Force it out of REVIEW so that if a required field became missing, it re-routes.
             # If nothing is missing, it will naturally fall back to REVIEW.
             dialogue.current_stage = DialogueStage.GREETING
             dialogue.current_question = None
        return state_copy, ActionIntent.ACKNOWLEDGE_UPDATE, dialogue.current_question
    elif validation.red_flags:
        return state_copy, ActionIntent.INFORM_SAFEGUARD, dialogue.current_question

    # 7. Review Stage Special Logic
    if dialogue.current_stage == DialogueStage.REVIEW:
        # Resolve user_accepted_review from explicit flag first, then fall back
        # to the LLM's extraction flag, and finally to the simple keyword heuristic.
        resolved_accepted: Optional[bool] = user_accepted_review
        if resolved_accepted is None and extraction_result is not None:
            resolved_accepted = extraction_result.user_confirmed_review
        if resolved_accepted is None and message is not None and message.text.strip():
            resolved_accepted = _detect_review_response(message.text)

        if resolved_accepted is True:
            dialogue.current_stage = DialogueStage.COMPLETED
            dialogue.completed = True
            dialogue.current_question = None
            return state_copy, ActionIntent.END_SESSION, None
        elif resolved_accepted is False:
            dialogue.clarification_count = 0
            return state_copy, ActionIntent.CLARIFY_INPUT, dialogue.current_question
        else:
            # If we couldn't determine their response, just repeat the review prompt.
            return state_copy, ActionIntent.INITIATE_REVIEW, dialogue.current_question

    # 8. Standard Stage Routing
    next_stage = find_next_incomplete_stage(dialogue.current_stage, dialogue, medical)

    if next_stage != dialogue.current_stage:
        dialogue.current_stage = next_stage
        dialogue.clarification_count = 0

    next_fields = get_stage_fields_to_collect(next_stage, medical)
    next_field = next_fields[0] if next_fields else None
    dialogue.current_question = next_field

    if next_stage == DialogueStage.REVIEW:
        dialogue.current_question = "review"
        return state_copy, ActionIntent.INITIATE_REVIEW, dialogue.current_question
    elif next_stage == DialogueStage.COMPLETED:
        dialogue.completed = True
        dialogue.current_question = None
        return state_copy, ActionIntent.END_SESSION, None
    else:
        if next_stage != state.dialogue_state.current_stage:
            return state_copy, ActionIntent.TRANSITION_STAGE, dialogue.current_question
        else:
            return state_copy, ActionIntent.ASK_MISSING_FIELD, dialogue.current_question
