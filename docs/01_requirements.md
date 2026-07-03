# Pre-Visit AI Voice Intake Agent

## Overview

The Pre-Visit AI Voice Intake Agent is a multilingual conversational assistant that conducts a structured medical intake interview before the patient meets the physician.

The system interacts with patients using natural voice conversations in English, and any Indian Vernacular language to collect clinically relevant information, organize it into a structured format, and generate a concise summary for the physician.

The agent improves consultation efficiency by reducing repetitive questioning while ensuring that doctors retain full authority over diagnosis and treatment decisions.

## Objectives

The system aims to:

- Reduce doctor consultation time spent on routine history taking.
- Improve the completeness of patient intake information.
- Support multilingual voice interactions.
- Detect emergency red flags requiring immediate attention.
- Produce structured, machine-readable patient intake data.
- Generate a concise physician-ready summary.

## Target Users

### Patients

Patients interact with the system before meeting the doctor.

The agent should accommodate:

- Limited medical knowledge
- Mixed English and Indian Vernacular language speech
- Incomplete answers
- Interruptions
- Elderly users
- First-time visitors

### Doctors

Doctors receive:

- Structured intake summary
- Important symptoms
- Red flag alerts
- Confidence scores
- Evidence traceability

## Functional Requirements

### FR-1 Voice Conversation

The system shall conduct natural spoken conversations.

---

### FR-2 Language Support

The system shall understand:

- English
- Indian Vernacular Languages (Hindi, Hinglish, Marathi, Gujarati, Kannada, Tamil, Telugu, Malayalam, Bengali, Punjabi, Odia, etc. ) 

---

### FR-3 Dynamic Questioning

The system shall ask follow-up questions based on previously collected information instead of following a fixed questionnaire.

---

### FR-4 Structured Intake

The system shall collect:

- Demographics
- Chief complaint
- Present illness
- Associated symptoms
- Medical history
- Current medications
- Allergies
- Family history
- Lifestyle information

---

### FR-5 Emergency Screening

The system shall identify possible emergency situations and mark consultations as high priority without providing diagnoses.

---

### FR-6 Session Summary

The system shall generate:

- Human-readable summary
- Structured JSON output

## Non-Functional Requirements

### Performance

- Average response latency below two seconds.
- Streaming voice interaction.
- Low operational cost.

### Reliability

- Handle incomplete responses.
- Handle interruptions.
- Maintain conversation context.

### Safety

- Never diagnose diseases.
- Never prescribe medications.
- Never recommend treatments.
- Escalate emergencies appropriately.

### Privacy

- Session memory only by default.
- Patient data prepared for secure downstream storage.

## Inputs

- Patient speech
- Conversation history

## Outputs

- Physician summary
- Structured patient intake JSON
- Confidence scores
- Red flag list
- Evidence traceability

## Out of Scope

The Pre-Visit Agent does not:

- Diagnose diseases
- Generate prescriptions
- Recommend treatments
- Generate the final EMR
- Perform ICD coding
- Recommend laboratory tests
- Replace physician decision making

## Success Criteria

The project is considered successful if it can:

- Conduct a complete multilingual intake conversation.
- Collect required clinical information with minimal manual correction.
- Generate a structured physician-ready summary.
- Correctly identify emergency red flags.
- Produce machine-readable output for downstream systems.

