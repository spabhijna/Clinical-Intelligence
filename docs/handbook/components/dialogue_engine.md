# Dialogue Engine Deep Dive

**Purpose**
The Dialogue Engine acts as the clinical reasoning brain of the system. It processes what the patient said, updates the medical record, checks for clinical red flags, decides what to do next, and generates the spoken response.

**Responsibilities**
- Extract structured clinical facts from raw transcripts using an LLM.
- Merge new facts into the patient's ongoing `MedicalState`.
- Validate the state against required clinical fields and red flags.
- Apply routing rules to determine if the agent should ask a follow-up, clarify, or end the session.
- Generate the natural language question to ask next.

**Key Classes**
- `DialogueGraph` (`src/engine/graph.py`): Orchestrates the entire turn sequence linearly.
- `ExtractionEngine` (`src/engine/extraction.py`): Calls the LLM to parse text into an `ExtractionResult` Pydantic model.
- `ResponseGenerator` (Protocol in `graph.py`, implemented in `generation.py`): Formulates the spoken response.

**Key Functions**
- `DialogueGraph.execute_turn(message, state)`: The main entry point.
- `ExtractionEngine.extract(message, state)`: Converts speech to JSON.
- `validate_medical_state(medical_state, stage)` (in `validation.py`): Checks for red flags (e.g., `check_cardiovascular_red_flags`) and missing fields.

**Inputs**
- `PatientMessage`: The transcribed text from the user.
- `ConversationState`: The current structured memory.

**Outputs**
- Spoken text (to be sent to TTS).
- `ActionIntent` (the chosen routing action).
- Updated `ConversationState`.

**Dependencies**
- `src/core/models.py` for state schemas.
- `src/llm/` for LLM provider access (Groq/Gemini) to perform extraction and generation.

**Common Failure Points**
- **LLM JSON Parsing:** The LLM may return malformed JSON during extraction, throwing an `InvalidLLMResponseError`.
- **Hallucinations:** The LLM might invent symptoms not spoken by the patient if the temperature is set too high or prompt instructions are ignored.
- **Low Confidence:** The LLM extraction confidence might fall below the threshold (default 0.7), causing valid facts to be ignored.

**Design Decisions & Tradeoffs**
- **Linear Graph Execution:** The sequence (Extract -> Update -> Validate -> Reason -> Generate) is rigidly enforced in code, rather than letting an LLM agent decide the tool sequence dynamically. *Tradeoff:* Extremely reliable and fast, but less flexible for highly unconstrained, non-linear conversations.
- **LLM Only for Language, Code for Logic:** The LLM only parses text and generates text. Validation (red flags) and routing rules are hardcoded Python. *Tradeoff:* Prevents the LLM from making unauthorized clinical decisions or getting stuck in loops, at the cost of requiring code changes for new clinical rules.
