# 04_data_models.md

# Data Model Specification (MVP)

## Purpose

This document defines the structured data models used throughout the Pre-Visit AI Voice Intake Agent.

These models are optimized for a hackathon MVP: they enforce strict contracts between system components while remaining lean, avoiding over-engineering, and focusing strictly on data that drives the live demonstration.

---

# 1. Enums

| Enum Name | Allowed Values |
| --- | --- |
| **Gender** | `MALE`, `FEMALE`, `OTHER`, `UNKNOWN` |
| **Severity** | `MILD`, `MODERATE`, `SEVERE`, `CRITICAL` |
| **ConditionStatus** | `ACTIVE`, `RESOLVED`, `UNKNOWN` |
| **DialogueStage** | `GREETING`, `CHIEF_COMPLAINT`, `HISTORY`, `SYMPTOMS`, `MEDICATIONS`, `ALLERGIES`, `LIFESTYLE`, `REVIEW`, `COMPLETED` |

---

# 2. IO & Messaging Models

Standardized models for data passing into and out of the Dialogue Manager.

## PatientMessage

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| text | string | Yes | Transcribed text from the user |
| timestamp | datetime | Yes | Time of utterance |
| language | string | Yes | Detected language code |
| confidence | float | No | ASR (Speech-to-Text) confidence |

## Question

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| text | string | Yes | The actual question to ask the patient |
| stage | DialogueStage | Yes | The stage this question belongs to |
| expected_answer | string | No | Hint on what data this question is trying to extract |

## AgentResponse

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| text | string | Yes | Text to be synthesized to speech |
| should_end_session | boolean | Yes | Flag to terminate the call |
| next_stage | DialogueStage | Yes | The stage the conversation is moving to |

---

# 3. State Management Models

## ConversationState

Represents the complete state of a consultation session.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| session_id | UUID | Yes | Unique consultation identifier |
| medical_state | MedicalState | Yes | Structured patient medical information |
| dialogue_state | DialogueState | Yes | Current conversation progress |
| validation_state | ValidationState | Yes | Completion status and critical alerts |

## MedicalState

Stores purely clinical information collected from the patient.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| patient_info | PatientInfo | Yes | Patient demographics |
| chief_complaint | ChiefComplaint | Yes | Primary reason for consultation |
| symptoms | List[Symptom] | No | Reported symptoms |
| past_history | List[MedicalCondition] | No | Past illnesses |
| medications | List[Medication] | No | Current medications |
| allergies | List[Allergy] | No | Known allergies |
| lifestyle | Lifestyle | No | Core lifestyle habits |

## ValidationState

Separates system-level verification from raw medical data.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| is_complete | boolean | Yes | Whether all required MVP fields are collected |
| missing_fields | List[string] | Yes | Required fields that have not been collected |
| red_flags | List[string] | Yes | Critical clinical alerts (e.g., chest pain) |

## DialogueState

Represents the conversational progress and routing.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| current_stage | DialogueStage | Yes | Current phase of the intake |
| current_question | string | No | The active question being asked |
| clarification_count | integer | Yes | Number of re-prompts for current stage |
| completed | boolean | Yes | Whether the intake is finished |

---

# 4. Clinical Entities

## PatientInfo

| Field | Type | Required |
| --- | --- | --- |
| patient_id | string | No |
| name | string | Yes |
| age | integer | No |
| gender | Gender | Yes |

## ChiefComplaint

| Field | Type | Required |
| --- | --- | --- |
| complaint | string | Yes |
| location | string | No |
| duration | string | No |
| severity | Severity | No |
| confidence | float | No |

## Symptom

| Field | Type | Required |
| --- | --- | --- |
| name | string | Yes |
| present | boolean | Yes |
| duration | string | No |
| severity | Severity | No |
| confidence | float | No |

## MedicalCondition

| Field | Type | Required |
| --- | --- | --- |
| condition | string | Yes |
| status | ConditionStatus | Yes |
| confidence | float | No |

## Medication

| Field | Type | Required |
| --- | --- | --- |
| name | string | Yes |
| dosage | string | No |
| confidence | float | No |

## Allergy

| Field | Type | Required |
| --- | --- | --- |
| allergen | string | Yes |
| severity | Severity | No |
| confidence | float | No |

## Lifestyle

| Field | Type | Required |
| --- | --- | --- |
| smoking | boolean | No |
| alcohol | boolean | No |
| occupation | string | No |

---

# 5. Output Models

## ConsultationSummary

Generated post-consultation to provide a rapid, clean overview for the attending physician.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| chief_complaint | string | Yes | Synthesized primary issue |
| symptoms | List[string] | No | Core symptoms |
| past_history | List[string] | No | Relevant past conditions |
| medications | List[string] | No | Current medications list |
| allergies | List[string] | No | Highlighted allergies |
| summary | string | No | Brief narrative synthesis |

---
