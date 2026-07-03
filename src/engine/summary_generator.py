"""Physician-facing consultation summary generator.

Transforms a completed ``MedicalState`` and ``ValidationState`` into a concise,
structured ``ConsultationSummary`` intended for the attending physician.

Strict responsibilities:
  - Read ``MedicalState`` and ``ValidationState``.
  - Produce a ``ConsultationSummary`` with all required clinical fields.
  - Generate a brief plain-text narrative in the style of a junior doctor handover.

This module MUST NOT:
  - Communicate with patients.
  - Modify or mutate any state object.
  - Perform dialogue routing, validation, or extraction.
  - Diagnose, recommend treatment, or invent clinical information.
  - Introduce any FastAPI or HTTP dependencies.
"""

import logging
from typing import List, Optional

from ..core.models import (
    Allergy,
    ChiefComplaint,
    ConsultationSummary,
    Gender,
    Lifestyle,
    MedicalCondition,
    MedicalState,
    Medication,
    PatientInfo,
    Symptom,
    ValidationState,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_NOT_REPORTED = "Not reported."
_NONE_REPORTED = "None reported."


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------


class SummaryGenerator:
    """Deterministically converts clinical state into a physician handover summary.

    This class is stateless and has no external dependencies.  It operates
    purely on the Pydantic models produced by the dialogue engine.

    Example usage::

        generator = SummaryGenerator()
        summary = generator.generate_summary(
            medical_state=state.medical_state,
            validation_state=state.validation_state,
        )
    """

    def generate_summary(
        self,
        medical_state: MedicalState,
        validation_state: ValidationState,
    ) -> ConsultationSummary:
        """Generate a structured physician-facing consultation summary.

        Builds every field deterministically from the provided state objects.
        No information is invented.  Missing data is labelled explicitly.

        Args:
            medical_state: Collected clinical data for the session.
            validation_state: Validation outcomes and red-flag alerts.

        Returns:
            A fully populated ``ConsultationSummary`` ready for the physician.
        """
        chief_complaint_str = self._format_chief_complaint(
            medical_state.chief_complaint
        )
        symptoms_list = self._format_symptoms(medical_state.symptoms)
        past_history_list = self._format_past_history(medical_state.past_history)
        medications_list = self._format_medications(medical_state.medications)
        allergies_list = self._format_allergies(medical_state.allergies)
        narrative = self._build_narrative(
            patient_info=medical_state.patient_info,
            chief_complaint=medical_state.chief_complaint,
            symptoms=medical_state.symptoms,
            past_history=medical_state.past_history,
            medications=medical_state.medications,
            allergies=medical_state.allergies,
            lifestyle=medical_state.lifestyle,
            red_flags=validation_state.red_flags,
            missing_fields=validation_state.missing_fields,
        )

        logger.debug(
            "SummaryGenerator: produced summary with %d symptoms, %d red flags, "
            "%d missing fields.",
            len(symptoms_list),
            len(validation_state.red_flags),
            len(validation_state.missing_fields),
        )

        return ConsultationSummary(
            chief_complaint=chief_complaint_str,
            symptoms=symptoms_list,
            past_history=past_history_list,
            medications=medications_list,
            allergies=allergies_list,
            summary=narrative,
        )

    # ------------------------------------------------------------------
    # Private field formatters — each returns a plain string or list of strings
    # ------------------------------------------------------------------

    @staticmethod
    def _format_chief_complaint(complaint: Optional[ChiefComplaint]) -> str:
        """Render the chief complaint as a short clinical phrase.

        Args:
            complaint: The extracted ``ChiefComplaint``, or ``None``.

        Returns:
            A short phrase describing the complaint, or ``_NOT_REPORTED``.
        """
        if complaint is None:
            return _NOT_REPORTED

        parts: List[str] = [complaint.complaint]

        if complaint.location:
            parts.append(f"located at {complaint.location}")

        if complaint.duration:
            parts.append(f"for {complaint.duration}")

        if complaint.severity:
            parts.append(f"({complaint.severity.value.lower()} severity)")

        return ", ".join(parts) + "."

    @staticmethod
    def _format_symptoms(symptoms: List[Symptom]) -> List[str]:
        """Convert symptom list to labelled plain strings.

        Only symptoms where ``present=True`` are included.

        Args:
            symptoms: All extracted ``Symptom`` objects.

        Returns:
            A list of formatted symptom strings, or an empty list.
        """
        lines: List[str] = []
        for s in symptoms:
            if not s.present:
                continue
            parts: List[str] = [s.name]
            if s.severity:
                parts.append(f"({s.severity.value.lower()})")
            if s.duration:
                parts.append(f"for {s.duration}")
            lines.append(" ".join(parts))
        return lines

    @staticmethod
    def _format_past_history(conditions: List[MedicalCondition]) -> List[str]:
        """Format past medical conditions with their current status.

        Args:
            conditions: All extracted ``MedicalCondition`` objects.

        Returns:
            A list of formatted condition strings, or an empty list.
        """
        lines: List[str] = []
        for c in conditions:
            status_label = c.status.value.lower().capitalize()
            lines.append(f"{c.condition} ({status_label})")
        return lines

    @staticmethod
    def _format_medications(medications: List[Medication]) -> List[str]:
        """Format current medications with optional dosage.

        Args:
            medications: All extracted ``Medication`` objects.

        Returns:
            A list of formatted medication strings, or an empty list.
        """
        lines: List[str] = []
        for m in medications:
            entry = m.name
            if m.dosage:
                entry += f" {m.dosage}"
            lines.append(entry)
        return lines

    @staticmethod
    def _format_allergies(allergies: List[Allergy]) -> List[str]:
        """Format known allergies with optional severity.

        Args:
            allergies: All extracted ``Allergy`` objects.

        Returns:
            A list of formatted allergy strings, or an empty list.
        """
        lines: List[str] = []
        for a in allergies:
            entry = a.allergen
            if a.severity:
                entry += f" ({a.severity.value.lower()} reaction)"
            lines.append(entry)
        return lines

    # ------------------------------------------------------------------
    # Narrative builder
    # ------------------------------------------------------------------

    def _build_narrative(
        self,
        patient_info: Optional[PatientInfo],
        chief_complaint: Optional[ChiefComplaint],
        symptoms: List[Symptom],
        past_history: List[MedicalCondition],
        medications: List[Medication],
        allergies: List[Allergy],
        lifestyle: Optional[Lifestyle],
        red_flags: List[str],
        missing_fields: List[str],
    ) -> str:
        """Compose the plain-text physician handover narrative.

        Writes in the voice of a junior doctor handing over a patient: short
        clinical sentences, no markdown, no diagnosis, no invented information.

        Args:
            patient_info: Patient demographics, or ``None``.
            chief_complaint: Primary presenting complaint, or ``None``.
            symptoms: List of extracted symptoms.
            past_history: List of past medical conditions.
            medications: List of current medications.
            allergies: List of known allergies.
            lifestyle: Lifestyle factors, or ``None``.
            red_flags: Critical clinical alerts from validation.
            missing_fields: Fields that were not collected during intake.

        Returns:
            A multi-line plain-text narrative string.
        """
        sections: List[str] = []

        # --- Opening line ---
        sections.append(self._opening_line(patient_info, chief_complaint))

        # --- History of present illness ---
        sections.append(self._hopi_section(chief_complaint))

        # --- Associated symptoms ---
        present_symptoms = [s for s in symptoms if s.present]
        if present_symptoms:
            symptom_lines = self._format_symptoms(present_symptoms)
            sections.append(
                "Associated symptoms:\n"
                + "\n".join(f"- {line}" for line in symptom_lines)
            )
        else:
            sections.append("Associated symptoms:\nNone reported.")

        # --- Past medical history ---
        if past_history:
            history_lines = self._format_past_history(past_history)
            sections.append(
                "Past medical history:\n"
                + "\n".join(f"- {line}" for line in history_lines)
            )
        else:
            sections.append("Past medical history:\n" + _NOT_REPORTED)

        # --- Medications ---
        if medications:
            med_lines = self._format_medications(medications)
            sections.append(
                "Medications:\n" + "\n".join(f"- {line}" for line in med_lines)
            )
        else:
            sections.append("Medications:\n" + _NONE_REPORTED)

        # --- Allergies ---
        if allergies:
            allergy_lines = self._format_allergies(allergies)
            sections.append(
                "Allergies:\n" + "\n".join(f"- {line}" for line in allergy_lines)
            )
        else:
            sections.append("Allergies:\n" + _NONE_REPORTED)

        # --- Lifestyle (only if clinically relevant data present) ---
        lifestyle_section = self._lifestyle_section(lifestyle)
        if lifestyle_section:
            sections.append(lifestyle_section)

        # --- Red flags ---
        if red_flags:
            sections.append(
                "Red flags:\n" + "\n".join(f"- {flag}" for flag in red_flags)
            )
        else:
            sections.append("Red flags:\nNone identified.")

        # --- Outstanding information ---
        if missing_fields:
            human_fields = [_FIELD_LABELS.get(f, f) for f in missing_fields]
            sections.append(
                "Outstanding information:\n"
                + "\n".join(f"- {label} not obtained." for label in human_fields)
            )
        else:
            sections.append("Outstanding information:\nNone. Intake complete.")

        return "\n\n".join(sections)

    # ------------------------------------------------------------------
    # Narrative helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _opening_line(
        patient_info: Optional[PatientInfo],
        chief_complaint: Optional[ChiefComplaint],
    ) -> str:
        """Produce the single-sentence opening demographic / complaint line.

        Args:
            patient_info: Patient demographics.
            chief_complaint: Primary presenting complaint.

        Returns:
            A short opening sentence, e.g. "45-year-old male presenting with…"
        """
        # Demographic fragment
        demo_parts: List[str] = []

        age = patient_info.age if patient_info else None
        gender = patient_info.gender if patient_info else None

        if age is not None:
            demo_parts.append(f"{age}-year-old")

        if gender and gender not in (Gender.UNKNOWN, None):
            demo_parts.append(gender.value.lower())

        demo = " ".join(demo_parts) if demo_parts else "Patient"

        # Complaint fragment
        if chief_complaint:
            severity_prefix = (
                f"{chief_complaint.severity.value.lower()} "
                if chief_complaint.severity
                else ""
            )
            complaint_text = f"{severity_prefix}{chief_complaint.complaint}"

            location_part = (
                f" ({chief_complaint.location})" if chief_complaint.location else ""
            )
            duration_part = (
                f" for {chief_complaint.duration}" if chief_complaint.duration else ""
            )

            return (
                f"{demo.capitalize()} presenting with "
                f"{complaint_text}{location_part}{duration_part}."
            )

        return f"{demo.capitalize()} presenting. Chief complaint not reported."

    @staticmethod
    def _hopi_section(chief_complaint: Optional[ChiefComplaint]) -> str:
        """Build the History of Present Illness (HoPI) section text.

        Args:
            chief_complaint: The extracted chief complaint, or ``None``.

        Returns:
            A short HoPI paragraph.
        """
        if chief_complaint is None:
            return "History of present illness:\n" + _NOT_REPORTED

        parts: List[str] = [f"Patient reports {chief_complaint.complaint}."]

        if chief_complaint.location:
            parts.append(f"Located at: {chief_complaint.location}.")

        if chief_complaint.duration:
            parts.append(f"Onset: {chief_complaint.duration}.")

        if chief_complaint.severity:
            parts.append(
                f"Severity: {chief_complaint.severity.value.lower().capitalize()}."
            )

        return "History of present illness:\n" + " ".join(parts)

    @staticmethod
    def _lifestyle_section(lifestyle: Optional[Lifestyle]) -> str:
        """Render the lifestyle section only when clinically relevant data exists.

        Omits the section entirely if ``lifestyle`` is ``None`` or all fields
        are ``None``.  Only includes boolean fields that have a definitive
        value (``True`` / ``False``); ``None`` means not collected.

        Args:
            lifestyle: Extracted lifestyle data, or ``None``.

        Returns:
            A formatted lifestyle string, or an empty string if not relevant.
        """
        if lifestyle is None:
            return ""

        lines: List[str] = []

        if lifestyle.smoking is not None:
            lines.append("Smoking: " + ("Yes" if lifestyle.smoking else "No"))

        if lifestyle.alcohol is not None:
            lines.append("Alcohol use: " + ("Yes" if lifestyle.alcohol else "No"))

        if lifestyle.occupation:
            lines.append(f"Occupation: {lifestyle.occupation}")

        if not lines:
            return ""

        return "Lifestyle:\n" + "\n".join(f"- {line}" for line in lines)


# ---------------------------------------------------------------------------
# Human-readable labels for missing field paths
# ---------------------------------------------------------------------------

_FIELD_LABELS: dict[str, str] = {
    "patient_info.name": "Patient name",
    "patient_info.age": "Patient age",
    "patient_info.gender": "Patient gender",
    "chief_complaint.complaint": "Chief complaint",
    "chief_complaint.duration": "Duration of complaint",
    "chief_complaint.severity": "Severity of complaint",
    "symptoms": "Symptom history",
    "past_history": "Past medical history",
    "medications": "Current medications",
    "allergies": "Allergy history",
    "lifestyle.smoking": "Smoking status",
    "lifestyle.alcohol": "Alcohol use",
    "lifestyle.occupation": "Occupation",
    "family_history": "Family history",
}
