from typing import List

from ..core.models import DialogueStage, MedicalState, Severity, ValidationState


def check_cardiovascular_red_flags(medical_state: MedicalState) -> List[str]:
    """Check for cardiovascular red flags (e.g., chest pain, cardiac arrest).

    Args:
        medical_state: The current MedicalState.

    Returns:
        List of warning strings if flags are detected, empty list otherwise.
    """
    flags: List[str] = []
    complaint_lower = (
        medical_state.chief_complaint.complaint.lower()
        if (medical_state.chief_complaint and medical_state.chief_complaint.complaint)
        else ""
    )
    if "chest pain" in complaint_lower or "heart attack" in complaint_lower:
        flags.append(
            "Cardiovascular warning: Chest pain or suspected heart attack reported."
        )

    for s in medical_state.symptoms:
        if s.present and s.name.lower() in ("chest pain", "angina"):
            flags.append(
                f"Cardiovascular warning: Present symptom '{s.name}' reported."
            )
    return flags


def check_respiratory_red_flags(medical_state: MedicalState) -> List[str]:
    """Check for respiratory red flags (e.g., difficulty breathing).

    Args:
        medical_state: The current MedicalState.

    Returns:
        List of warning strings if flags are detected, empty list otherwise.
    """
    flags: List[str] = []
    complaint_lower = (
        medical_state.chief_complaint.complaint.lower()
        if (medical_state.chief_complaint and medical_state.chief_complaint.complaint)
        else ""
    )
    if (
        "difficulty breathing" in complaint_lower
        or "shortness of breath" in complaint_lower
        or "stridor" in complaint_lower
    ):
        flags.append(
            "Respiratory warning: Difficulty breathing or shortness of breath reported."
        )

    for s in medical_state.symptoms:
        if s.present and s.name.lower() in (
            "difficulty breathing",
            "shortness of breath",
            "dyspnea",
        ):
            flags.append(f"Respiratory warning: Present symptom '{s.name}' reported.")
    return flags


def check_neurological_red_flags(medical_state: MedicalState) -> List[str]:
    """Check for neurological red flags (e.g., stroke, confusion).

    Args:
        medical_state: The current MedicalState.

    Returns:
        List of warning strings if flags are detected, empty list otherwise.
    """
    flags: List[str] = []
    complaint_lower = (
        medical_state.chief_complaint.complaint.lower()
        if (medical_state.chief_complaint and medical_state.chief_complaint.complaint)
        else ""
    )
    neuro_keywords = [
        "stroke",
        "seizure",
        "unconscious",
        "confusion",
        "slurred speech",
        "weakness on one side",
    ]
    for kw in neuro_keywords:
        if kw in complaint_lower:
            flags.append(
                f"Neurological warning: Suspected '{kw}' reported in chief complaint."
            )

    for s in medical_state.symptoms:
        if s.present:
            s_name_lower = s.name.lower()
            for kw in neuro_keywords:
                if kw in s_name_lower:
                    flags.append(
                        f"Neurological warning: Present symptom '{s.name}' reported."
                    )
    return flags


def check_systemic_red_flags(medical_state: MedicalState) -> List[str]:
    """Check for systemic red flags (e.g., severe bleeding, critical severity symptoms).

    Args:
        medical_state: The current MedicalState.

    Returns:
        List of warning strings if flags are detected, empty list otherwise.
    """
    flags: List[str] = []
    complaint_lower = (
        medical_state.chief_complaint.complaint.lower()
        if (medical_state.chief_complaint and medical_state.chief_complaint.complaint)
        else ""
    )
    if "severe bleeding" in complaint_lower or "hemorrhage" in complaint_lower:
        flags.append("Systemic warning: Severe bleeding reported.")

    for s in medical_state.symptoms:
        if s.present:
            if s.severity == Severity.CRITICAL:
                flags.append(
                    f"Critical severity warning: Symptom '{s.name}' is marked as CRITICAL."
                )
            if "bleeding" in s.name.lower() and s.severity in (
                Severity.SEVERE,
                Severity.CRITICAL,
            ):
                flags.append(
                    f"Bleeding warning: Severe/critical bleeding symptom '{s.name}' reported."
                )
    return flags


def get_missing_fields_for_stage(
    medical_state: MedicalState, stage: DialogueStage
) -> List[str]:
    """Identifies missing fields required or expected for the current DialogueStage.

    Args:
        medical_state: The current MedicalState.
        stage: The current DialogueStage.

    Returns:
        A list of missing field names.
    """
    missing: List[str] = []

    if stage == DialogueStage.GREETING:
        if not medical_state.patient_info or not medical_state.patient_info.name:
            missing.append("patient_info.name")
        if not medical_state.patient_info or not medical_state.patient_info.gender:
            missing.append("patient_info.gender")

    elif stage == DialogueStage.CHIEF_COMPLAINT:
        if (
            not medical_state.chief_complaint
            or not medical_state.chief_complaint.complaint
        ):
            missing.append("chief_complaint.complaint")

    elif stage == DialogueStage.SYMPTOMS:
        if not medical_state.symptoms:
            missing.append("symptoms")

    elif stage == DialogueStage.HISTORY:
        if not medical_state.past_history:
            missing.append("past_history")

    elif stage == DialogueStage.MEDICATIONS:
        if not medical_state.medications:
            missing.append("medications")

    elif stage == DialogueStage.ALLERGIES:
        if not medical_state.allergies:
            missing.append("allergies")

    elif stage == DialogueStage.LIFESTYLE:
        if not medical_state.lifestyle:
            missing.append("lifestyle")
        else:
            if (
                medical_state.lifestyle.smoking is None
                and medical_state.lifestyle.alcohol is None
                and medical_state.lifestyle.occupation is None
            ):
                missing.append("lifestyle")

    return missing


def is_intake_complete(medical_state: MedicalState) -> bool:
    """Determines whether the core required fields for the intake are collected.

    Args:
        medical_state: The current MedicalState.

    Returns:
        True if all required fields are present, else False.
    """
    if not medical_state.patient_info or not medical_state.patient_info.name:
        return False
    if not medical_state.patient_info or not medical_state.patient_info.gender:
        return False
    if not medical_state.chief_complaint or not medical_state.chief_complaint.complaint:
        return False
    return True


def validate_medical_state(
    medical_state: MedicalState, stage: DialogueStage
) -> ValidationState:
    """Performs validation on the medical state for a given stage.

    Returns a new ValidationState containing completion status, missing fields, and red flags.
    Does not mutate any inputs.

    Args:
        medical_state: The current MedicalState.
        stage: The current DialogueStage.

    Returns:
        A new ValidationState instance.
    """
    # 1. Identify missing fields for the current stage
    missing_fields = get_missing_fields_for_stage(medical_state, stage)

    # 2. Detect red flags
    red_flags: List[str] = []
    red_flags.extend(check_cardiovascular_red_flags(medical_state))
    red_flags.extend(check_respiratory_red_flags(medical_state))
    red_flags.extend(check_neurological_red_flags(medical_state))
    red_flags.extend(check_systemic_red_flags(medical_state))

    # 3. Determine if intake is complete overall
    is_complete = is_intake_complete(medical_state)

    return ValidationState(
        is_complete=is_complete,
        missing_fields=missing_fields,
        red_flags=red_flags,
    )
