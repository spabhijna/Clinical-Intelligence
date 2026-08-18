# State Management Deep Dive

**Purpose**
Provides a strongly-typed, single source of truth for the entire conversational session. It prevents different modules (like the Extractor and the Validator) from having out-of-sync data.

**Responsibilities**
- Define the schemas for all clinical entities (Symptoms, Medications, Chief Complaint).
- Define conversation metadata (Current Stage, Clarification Count).
- Enforce basic data typing (e.g., Severity Enums).

**Key Classes (Pydantic Models in `src/core/models.py`)**
- `ConversationState`: The root object wrapping everything. Contains a UUID `session_id`.
- `MedicalState`: The clinical facts (patient info, chief complaint, lists of symptoms/allergies).
- `DialogueState`: The conversational progress (current stage, active question).
- `ValidationState`: Output from the Validator (missing fields, red flags).

**Inputs**
- JSON payloads from the LLM Extractor (which are coerced into these Pydantic models).

**Outputs**
- Serialized JSON strings provided to the LLM prompts for context.
- Final `ConsultationSummary` object.

**Dependencies**
- `pydantic.BaseModel`

**Common Failure Points**
- **LLM Schema Mismatch:** If the prompt is updated but the Pydantic model is not (or vice-versa), the LLM might return fields that Pydantic rejects, causing `ValidationError`.
- **Deep Copy Issues:** If state is mutated directly instead of using `.model_copy(deep=True)`, it can cause race conditions or unintended side-effects across the linear pipeline.

**Design Decisions & Tradeoffs**
- **Enums over Free Text:** Fields like `Severity` (MILD, MODERATE, SEVERE, CRITICAL) and `ConditionStatus` use Python Enums. *Tradeoff:* Forces the LLM to output consistent values, making validation much easier, but occasionally the LLM might struggle to map a vague patient statement into a rigid enum.
- **Single Source of Truth:** Everything is stored in `ConversationState`. *Tradeoff:* The object grows large over a long conversation, increasing the token context required when feeding it back to the LLM.
