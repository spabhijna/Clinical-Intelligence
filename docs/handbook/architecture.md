# High-Level Overview

## Purpose of the Project
The Pre-Visit AI Voice Intake Agent is a conversational assistant that conducts a structured medical intake interview with patients *before* they meet their physician. It collects clinically relevant information (chief complaints, medical history, etc.) via a natural, multilingual voice conversation, and synthesizes a structured, physician-ready summary. This saves doctors time on routine history-taking while keeping them in full control of diagnosis and treatment.

## Major Features
- **Voice Conversation**: Real-time, streaming spoken interactions.
- **Multilingual Support**: Understands English and Indian Vernacular languages (Hindi, Hinglish, Marathi, etc.).
- **Dynamic Questioning**: Adapts follow-up questions based on patient answers rather than following a rigid script.
- **Structured Intake**: Extracts demographic details, symptoms, past history, and more into structured formats.
- **Emergency Screening**: Flags potential emergencies to escalate priority (without diagnosing).
- **Session Summarization**: Generates both human-readable physician summaries and structured JSON outputs.

## Overall Architecture
The system uses a pipeline architecture separating AI-driven conversational reasoning from rigid business logic and state management. 
1. The patient speaks via the frontend.
2. The voice is transcribed into text.
3. A Dialogue Manager uses an LLM to interpret the text and decide the next move.
4. A State Manager stores extracted information.
5. A Validator ensures the data collected is complete and consistent.
6. The process iterates until the necessary information is gathered, at which point the final summary is generated.

## Mermaid Architecture Diagram

```mermaid
flowchart TD
    Patient((Patient)) <-->|Voice Stream| Frontend[Frontend Client]
    
    subgraph Core System
        Frontend -->|Raw Audio| STT[Deepgram Speech-to-Text]
        STT -->|Transcript| DM[Dialogue Manager]
        
        DM <-->|Read / Update| State[(Conversation State)]
        
        State --> Validator[Validator]
        Validator -->|Missing / Conflict Info| DM
        
        DM -->|Text Response| TTS[Sarvam Text-to-Speech]
        
        State --> SummaryGen[Summary Generator]
    end
    
    TTS -->|Synthesized Voice| Frontend
    SummaryGen -->|Doctor Summary| Doctor((Physician))
    SummaryGen -->|JSON payload| EHR[(EHR/Downstream)]
```

## Major Folders
- **`src/`**: The main Python application code.
  - **`src/api/`**: FastAPI routes and endpoints.
  - **`src/core/`**: Core data models (e.g., Conversation State) and infrastructure.
  - **`src/engine/`**: The dialogue management, clinical reasoning, and extraction logic.
  - **`src/llm/`**: Integrations with language models.
  - **`src/services/`**: Supporting services.
  - **`src/voice/`**: Audio streaming and WebSocket management.
- **`frontend/`**: The web-based client interface for patients to speak to the agent.
- **`docs/`**: Existing project documentation and architectural notes.
- **`graphify-out/`**: Codebase knowledge graph and extracted structures.

## External Services Used
- **Deepgram**: Real-time, streaming Speech-to-Text (STT).
- **Sarvam AI**: Text-to-Speech (TTS) optimized for Indian languages.
- **Google GenAI / Groq**: Used for language model interactions (conversational reasoning, extraction) via the `google-genai` and `groq` libraries.

## Main Technologies/Frameworks
- **Backend Framework**: Python (>=3.12) with **FastAPI** & **Uvicorn** for HTTP/WebSocket serving.
- **Data Validation & Modeling**: **Pydantic** and **Pydantic Settings** for typing and parsing state structures.
- **Real-Time Communication**: **WebSockets** for streaming audio between the frontend and backend.
- **Frontend**: Vanilla JavaScript (`app.js`), HTML, and CSS for a lightweight client.

## How Everything Communicates
1. **Frontend to Backend**: The patient's microphone audio is captured in chunks by `app.js` and sent to the backend via a WebSocket connection.
2. **Backend to STT**: The FastAPI WebSocket handler forwards the incoming audio stream to Deepgram.
3. **STT to Logic**: Deepgram returns real-time text transcripts.
4. **Logic Loop**: The backend takes the transcript, runs it through the LLM via the Dialogue Manager to extract new clinical facts, updates the Conversation State, and runs the Validator.
5. **Logic to TTS**: If more information is needed, the Dialogue Manager generates a text question, which is sent to Sarvam AI.
6. **TTS to Frontend**: Sarvam AI returns an audio stream that the backend pushes back down the WebSocket to the patient's browser for playback.
