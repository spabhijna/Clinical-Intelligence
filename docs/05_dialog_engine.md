# 05_dialogue_engine.md

# Dialogue Engine Specification

## Purpose

This document defines the deterministic logic layer and state machine for the AI Intake Agent. It outlines the dual-prompt execution loop, state transition rules, conversation memory rules, and failure recovery.

By strictly isolating data extraction from conversational reasoning, we ensure lower token usage, reliable debugging, and a repeatable, hallucination-free demo.

---

## 1. Core Execution Loop (The Graph)

Every turn of the conversation executes a strict sequence of operations.

1. **Ingest (`PatientMessage`)**: Receive the transcribed text and ASR confidence.
2. **Information Extraction**: Pass the `PatientMessage` and `ConversationState` to the Extraction LLM.
* **Output:** Purely structured JSON matching our clinical models. This prompt must *never* generate conversational text.


3. **State Update**: Process the extracted JSON.
* **Confidence Check:** If the extraction confidence is below the defined threshold, do *not* update the state. Flag for clarification.
* **Apply Updates:** Merge valid extractions into the `MedicalState`.


4. **Validate**: Evaluate the updated `MedicalState` against system rules to update `ValidationState`. Checks include:
* Missing required fields.
* Consistency and contradictions (e.g., Age = 5, Occupation = Software Engineer).
* Red flags (e.g., chest pain, severe bleeding).


5. **Dialogue Reasoning (Determine Intent)**: Based on `ValidationState` and `DialogueState`, determine the atomic intent of the next system action (e.g., `ASK_DURATION`, `CLARIFY_CONTRADICTION`, `MOVE_TO_NEXT_STAGE`).
6. **Generate Response**: Pass the determined intent to the Generation LLM (or use templated responses) to formulate the actual spoken reply and update `DialogueState.current_question`.

---

## 2. Conversation Memory Rules

To maintain a natural, intelligent conversational flow, the Dialogue Engine must strictly adhere to the following rules:

* **No Repetition:** Never ask questions that have already been answered or inferred.
* **Smart Follow-Ups:** Use previous answers to ground follow-up questions (e.g., *"You mentioned the fever started 2 days ago. How high has it been?"*).
* **Prefer Clarification:** If an answer is ambiguous, clarify the specific ambiguity rather than repeating the original question.

---

## 3. Stage Progression & Routing logic

The engine follows a linear stage progression to ensure completion.

**Progression Order:** `GREETING` → `CHIEF_COMPLAINT` → `SYMPTOMS` → `HISTORY` → `MEDICATIONS` → `ALLERGIES` → `LIFESTYLE` → `REVIEW` → `COMPLETED`

**Volunteered Information Override:** The Dialogue Engine follows the stage progression as the default conversation order. However, information volunteered by the patient *may populate future stages without requiring additional questions*. (e.g., If a patient in `CHIEF_COMPLAINT` says *"I have diabetes and my chest hurts"*, the `HISTORY` stage is opportunistically populated and skipped later if complete).

### Routing Decision Table

This table dictates the output of the **Dialogue Reasoning** node.

| Condition | Action Intent | Next Step |
| --- | --- | --- |
| ASR/Extraction confidence < threshold | `CLARIFY_INPUT` | Ask patient to repeat/clarify |
| Missing required field in current stage | `ASK_MISSING_FIELD` | Generate question for field |
| Contradiction detected in validation | `CLARIFY_CONTRADICTION` | Ask patient to resolve conflict |
| Correction detected in input | `ACKNOWLEDGE_UPDATE` | Update state silently, continue |
| Off-topic information provided | `STORE_AND_REDIRECT` | Store data, gently return to topic |
| Red flag detected | `INFORM_SAFEGUARD` | Inform patient doctor will review immediately, continue |
| Validation complete for current stage | `TRANSITION_STAGE` | Move to next stage, ask first question |
| All stages complete | `INITIATE_REVIEW` | Read summary to patient |
| Review accepted | `END_SESSION` | Transition to `COMPLETED` |

---

## 4. Handling Corrections (The Overwrite Rule)

Patients frequently self-correct (e.g., *"Actually, the pain is in my left knee, not the right"*).

* The extraction prompt is specifically instructed to identify corrections in the `PatientMessage`.
* **Latest Extraction Wins:** Corrections replace the stored value immediately without requiring explicit deletion of the previous value.
* We do not maintain a historical array of overwritten values in the `MedicalState`.

---

## 5. Failure Recovery

When the agent fails to understand the user or extract valid information, it follows a strict escalation path to prevent infinite loops (tracked by `clarification_count`):

1. **Attempt 1 (Speech not understood):** Repeat the question naturally (*"I'm sorry, I didn't quite catch that. Could you repeat?"*).
2. **Attempt 2 (Still not understood):** Rephrase the question or offer options (*"Are you currently taking any medications? For example, for blood pressure?"*).
3. **Attempt 3 (Max failures reached):** Skip the question, mark the field as `UNKNOWN`, and continue to the next requirement.

---

## 6. Termination Criteria

The session ends, and the system transitions to `COMPLETED` when:

* **Primary Success:** `ValidationState.is_complete == True` AND the patient accepts the final summary in the `REVIEW` stage.
* **Emergency Bailout:** The patient explicitly asks for human help or states a life-threatening emergency requiring immediate 911 instruction.
* **System Failure Bailout:** Cumulative `clarification_count` exceeds the global maximum (e.g., 5 total failures across the session), prompting the agent to gracefully end the intake and save the partial summary.