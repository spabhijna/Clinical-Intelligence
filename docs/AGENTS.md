# AGENTS.md

# AI Coding Agent Instructions

## Purpose

This document contains the strict operational guidelines for any AI coding assistant (Claude, Cursor, etc.) working on the Pre-Visit AI Voice Intake Agent.

Read this document entirely before writing or modifying any code.

---

## 1. The Prime Directives

1. **Do Not Redesign the Architecture:** The system architecture, data models (`04_data_models.md`), and dialogue reasoning loop (`05_dialogue_engine.md`) are finalized. Your job is to *implement* them, not *re-imagine* them. Do not add generic wrappers, complex inheritance, or abstract factory patterns unless explicitly requested.
2. **Implement One Module at a Time:** Do not attempt to generate the entire repository in one prompt. Write one file/module, verify it against the specifications, ask for the user's review, and only proceed to the next module upon approval.
3. **File Creation Policy:** Do not create additional files or folders unless explicitly requested. Only implement the file requested by the user.
4. **Implementation Completeness:** Do not leave `TODO`s, placeholders, `NotImplementedError`, or stub methods unless explicitly requested. Every generated module must be runnable.
5. **Hackathon MVP Mindset:** Optimize for a flawless live demo. Prioritize speed, reliability, and deterministic behavior over edge-case perfection or future-proofing.

---

## 2. Decision Hierarchy

If there is a conflict or ambiguity between documents, follow this strict resolution order:

1. `04_data_models.md` (Highest Priority)
2. `05_dialogue_engine.md`
3. `AGENTS.md` (This document)
4. `02_architecture.md`
5. `01_requirements.md` (Lowest Priority)

Do not invent new behavior to resolve conflicts. Follow the higher document.

---

## 3. Tech Stack & Architectural Patterns

* **Language:** Python 3.11+.
* **Environment:** Always ensure the virtual environment is actively sourced/activated before running commands or executing code.
* **Dependency Management:** Use `uv` exclusively. **Do not use `pip install`.** Add new dependencies using `uv add <package>` and ensure all dependencies are strictly tracked in `pyproject.toml`.
* **Dependency Rules:** Prefer the Python standard library. Do not introduce new third-party libraries unless they are required by the architecture.
* **API Framework:** FastAPI.
* **Data Validation:** Pydantic v2 (strictly mapping to `04_data_models.md`).
* **Dialogue Engine Pattern:** Implement the dialogue engine as a deterministic state machine. The implementation may use a custom Python state machine or a framework like LangGraph, provided it strictly follows the 5-node architecture defined in `05_dialogue_engine.md`.

---

## 4. Project Structure

Adhere to the following directory structure to keep the domain logic completely isolated from the API routing:

```text
src/
├── api/
│   ├── main.py              # FastAPI application and route definitions
│   └── dependencies.py      # Dependency injection 
├── core/
│   ├── config.py            # Environment variables and configuration
│   └── models.py            # Pydantic models (from 04_data_models.md)
├── engine/
│   ├── graph.py             # The state machine / workflow definition
│   ├── extraction.py        # LLM calls for structured JSON extraction
│   ├── reasoning.py         # Deterministic routing & intent decision logic
│   └── generation.py        # LLM/Template calls for spoken responses
└── services/
    └── conversation_store.py # In-memory session state management

```

---

## 5. Coding Standards & Style

* **Strict Type Hinting:** Every function, method, and variable must have explicit Python type hints. Use Pydantic models for all data passing between the API and the Engine.
* **Pure Functions for Routing:** The logic that decides the `next_stage` or `intent` must be a pure function. It takes `ConversationState` as input and returns an action. It must not have side effects.
* **Prompt Files:** Store prompts as standalone template strings (e.g., in a `prompts.py` file or similar config) or separate text files. Never embed large prompts directly inside business logic.
* **Code Style:** Keep functions under approximately 50 lines when practical. Prefer small composable functions. Avoid deeply nested conditionals. Avoid classes with multiple unrelated responsibilities.
* **Repository Rules:** Do not modify existing public interfaces without explicit approval. New modules must integrate with existing models rather than redefining them.

---

## 6. State Management & Testing

* **In-Memory Only:** For the MVP, store `ConversationState` in memory (e.g., a Python dictionary keyed by `session_id`). Do not set up a database.
* **Immutability Principle:** When updating `MedicalState`, create and return a modified copy of the state rather than mutating objects in place.
* **The Overwrite Rule:** If the extraction layer identifies a new value for an existing field (a patient correction), overwrite the previous value entirely.
* **Testing:** Every module should expose deterministic behavior that can be tested independently. Avoid hidden global state.

---

## 7. Error Handling & Fallbacks

* **Never Crash the API:** The FastAPI layer must catch all exceptions from the Dialogue Engine.
* **LLM Output Parsing:** Wrap all LLM extraction calls in `try/except` blocks. If the LLM returns invalid JSON, do not update the state, and trigger a fallback intent to gracefully ask the user to repeat.
* **Logging:** Use Python's standard `logging` module. Log only meaningful events. Verbose logging should be configurable and disabled by default.