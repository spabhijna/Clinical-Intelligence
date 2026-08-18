# Project Map

This document explains the purpose of every top-level folder in the repository to help you navigate the codebase.

## `src/` (Core Application)
**Purpose:** Contains the entirety of the production backend Python code.
**Responsibilities:** Hosting the API, managing the dialogue flow, validating medical state, and streaming audio.
**Dependencies:** `fastapi`, `pydantic`, `google-genai`/`groq`, `deepgram-sdk`, `sarvamai`, `websockets`.
**Important Sub-folders:**
- `src/api/`: FastAPI routes and middleware (e.g., WebSocket endpoints).
- `src/core/`: Pydantic data models (e.g., `ConversationState`) and global configs.
- `src/engine/`: The "brains" (Dialogue Manager, Validator, Extractor).
- `src/llm/`: Wrappers for calling LLM providers (Groq/Gemini).
- `src/services/`: External service integrations (e.g., Deepgram, Sarvam).
- `src/voice/`: Audio streaming logic and pipeline orchestration.
**Should I understand it immediately?** **Yes**. This is where 99% of the application logic lives.

## `frontend/` (Client Interface)
**Purpose:** Provides a lightweight browser interface for patients to communicate with the system.
**Responsibilities:** Capturing microphone audio, streaming it via WebSockets, playing synthesized audio, and showing connection status.
**Important Files:** `app.js` (Web Audio API and WebSocket logic), `index.html`.
**Dependencies:** None (Vanilla JS/HTML).
**Should I understand it immediately?** **Yes**, if you are working on the audio capture or playback mechanisms. Otherwise, it can wait.

## `docs/` (Documentation)
**Purpose:** Stores architectural decisions, requirements, and this generated knowledge base.
**Responsibilities:** Onboarding new developers, preserving design intent.
**Important Files:** `docs/handbook/*` (your learning materials), `01_requirements.md`.
**Dependencies:** None.
**Should I understand it immediately?** **Yes**, read the handbook before touching the code.

## `scripts/` (Utility & Pipeline Tests)
**Purpose:** Contains standalone scripts to test various components in isolation or end-to-end.
**Responsibilities:** Validating external APIs (Deepgram, Sarvam TTS) and running the voice pipeline without starting the full FastAPI server.
**Important Files:** `test_voice_pipeline.py`, `test_deepgram.py`.
**Dependencies:** The `src/` module.
**Should I understand it immediately?** **Later**. Use these when you need to debug a specific integration (e.g., TTS is failing).

## `tests/` (Automated Test Suite)
**Purpose:** Contains unit and integration tests driven by `pytest`.
**Responsibilities:** Ensuring core logic (like extraction or dialogue progression) doesn't break during refactors.
**Important Files:** `test_full_conversation.py`.
**Dependencies:** `pytest`.
**Should I understand it immediately?** **Later**. Review them when you are ready to write new features.

## `scratch/` (Experimental Code)
**Purpose:** A playground for rapid prototyping and one-off experiments.
**Responsibilities:** Testing LLM prompts (`test_generation_v2.py`), checking WebSockets (`test_ws_conn.py`), or experimenting with new library versions.
**Dependencies:** Various depending on the script.
**Should I understand it immediately?** **No**. You can largely ignore this folder.

## `graphify-out/` (Knowledge Graph)
**Purpose:** Automatically generated dependency graphs and documentation artifacts created by Graphify.
**Responsibilities:** Helping AI agents and humans explore codebase relationships.
**Important Files:** `GRAPH_REPORT.md` (high-level structural summary).
**Dependencies:** Codebase AST.
**Should I understand it immediately?** **No**. 

## `wavfiles/` & Root Level `.wav` files
**Purpose:** Temporary storage for audio output generated during testing (e.g., `assistant_response.wav`, `output_sarvam.wav`).
**Responsibilities:** Debugging audio synthesis and STT artifacts.
**Should I understand it immediately?** **No**. These are just test artifacts.

## `.agents/`
**Purpose:** Configuration and custom rules for the AI coding assistant.
**Responsibilities:** Instructing AI on how to interact with the repository.
**Should I understand it immediately?** **No**.
