# Execution Flow

This document identifies the most common execution paths in the system and explains how data moves through them.

## 1. Application Startup

**Entry Point:** `src/api/main.py` (`if __name__ == "__main__": uvicorn.run(...)`)
**Sequence:**
1. FastAPI application `app` is instantiated.
2. CORS middleware is configured.
3. Routers are included:
   - `api_router` from `src/api/routes.py` (standard REST endpoints, health checks, etc.)
   - `voice_router` from `src/api/websocket.py` (the `/api/v1/voice/ws` endpoint)
4. Uvicorn starts the ASGI server listening on port 8000.
**Output:** The system is ready to accept HTTP and WebSocket connections.

## 2. Voice Session Lifecycle

**Entry Point:** `src/api/websocket.py` (`voice_stream`) -> `src/voice/websocket_manager.py` (`WebSocketManager.handle`)
**Sequence:**
1. **Connection Accepted:** Client connects to `/api/v1/voice/ws`. `WebSocketManager` accepts it and assigns a UUID.
2. **Session Initialization:** Creates an `AudioSession` to track state (turns, active chunks) and a `VoicePipeline` via a factory dependency.
3. **Concurrent Processing:** Two asynchronous tasks are spun up:
   - `_receive_audio`: A `while True` loop reading binary frames from the client WebSocket, wrapping them in `AudioChunk`, and forwarding to the STT provider (via `pipeline.send_audio()`).
   - `_send_responses`: An `async for` loop reading synthesized `SpeechResponse` chunks from the pipeline and sending them to the client WebSocket.
4. **Teardown:** On disconnect or error, the `_teardown` method closes the STT/TTS streams and terminates the WebSocket connection gracefully.
**Important Classes:** `WebSocketManager`, `AudioSession`, `VoicePipeline`

## 3. The Voice Pipeline & Dialogue Engine Loop

**Entry Point:** `src/voice/pipeline.py` (STT provider callbacks invoking the Dialogue Engine)
**Sequence:**
1. Deepgram STT yields a final transcript (a `TranscriptionResult`).
2. The Pipeline wraps it as a `PatientMessage` and calls `DialogueGraph.execute_turn(message, state)`.
3. The Dialogue Graph orchestrates the medical reasoning sequence (detailed below).
4. The resulting text is sent to the TTS provider (Sarvam AI) as a `SpeechRequest`.
5. Sarvam AI yields audio chunks, which the Pipeline relays back to the `WebSocketManager`.
**Important Classes:** `DeepgramSTT`, `SarvamTTS`, `DialogueGraph`

## 4. Dialogue Graph Execution

**Entry Point:** `src/engine/graph.py` (`DialogueGraph.execute_turn`)
**Sequence:**
The graph enforces a strict, linear pipeline for processing a patient's transcript.

1. **Extraction (`_node_extraction`):** Calls `ExtractionEngine` to run an LLM prompt. Analyzes the `PatientMessage` against the current state to extract clinical facts, determine if the user went off-topic, or corrected previous info. 
2. **State Update (`_node_state_update`):** If extraction confidence > threshold, merges the new facts into the `MedicalState`.
3. **Validation (`_node_validation`):** Passes the updated `MedicalState` to the Validator. Checks for missing mandatory fields or logical contradictions based on the current `DialogueStage`.
4. **Reasoning (`_node_reasoning`):** Uses rules to determine the `ActionIntent` (e.g., `CLARIFY_INFO`, `ASK_NEXT_QUESTION`, `SUMMARIZE_AND_END`). Decides what field to collect next based on validation gaps.
5. **Response Generation (`_node_response_generation`):** Takes the `ActionIntent` and the target field, and uses an LLM to generate a natural, spoken language response asking for that information.

**Data Transformations:** `TranscriptionResult` → `PatientMessage` → `ExtractionResult` → updated `ConversationState` → `ActionIntent` → `str` (Spoken Response text).

## Sequence Diagram

```mermaid
sequenceDiagram
    participant Patient
    participant Frontend
    participant WSManager
    participant Pipeline
    participant STT as Deepgram STT
    participant Graph as Dialogue Graph
    participant TTS as Sarvam TTS

    Patient->>Frontend: Speaks
    Frontend->>WSManager: WebSocket Binary Chunks
    WSManager->>Pipeline: send_audio(chunk)
    Pipeline->>STT: Stream Audio
    STT-->>Pipeline: Final Transcript
    
    Pipeline->>Graph: execute_turn(transcript, state)
    activate Graph
    Graph->>Graph: 1. Extract Facts (LLM)
    Graph->>Graph: 2. Update Medical State
    Graph->>Graph: 3. Validate
    Graph->>Graph: 4. Determine Next Intent
    Graph->>Graph: 5. Generate Text Response (LLM)
    Graph-->>Pipeline: (Spoken Text, Updated State)
    deactivate Graph
    
    Pipeline->>TTS: SpeechRequest(Text)
    TTS-->>Pipeline: Stream Audio Bytes
    Pipeline-->>WSManager: SpeechResponse(Audio)
    WSManager-->>Frontend: WebSocket Binary Chunks
    Frontend->>Patient: Plays Audio
```
