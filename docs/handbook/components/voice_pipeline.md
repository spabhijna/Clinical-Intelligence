# Voice Pipeline Deep Dive

**Purpose**
The Voice Pipeline orchestrates the real-time, streaming audio session. It bridges the gap between raw WebSocket bytes, the external Speech-to-Text (STT) and Text-to-Speech (TTS) providers, and the Dialogue Engine.

**Responsibilities**
- Manage the lifecycle of a single WebSocket connection.
- Forward audio chunks to Deepgram STT.
- Listen for transcript events and trigger the Dialogue Engine on "Final" utterances.
- Send the generated text response to Sarvam TTS.
- Stream the synthesized audio chunks back to the client via WebSockets.

**Key Classes**
- `WebSocketManager` (`src/voice/websocket_manager.py`): Handles the raw ASGI WebSocket lifecycle.
- `VoicePipeline` (`src/voice/pipeline.py`): Orchestrates the STT → Dialogue → TTS data flow without touching network logic directly.
- `AudioSession` (`src/voice/audio_session.py`): Tracks session metrics like turn counts, byte counts, and play states.

**Key Functions**
- `WebSocketManager.handle(websocket)`: Accepts the connection and spins up concurrent tasks for receiving and sending audio.
- `VoicePipeline.receive()`: An async generator that yields `SpeechResponse` audio chunks as they arrive from TTS, after invoking the dialogue turn.
- `VoicePipeline.send_audio(chunk)`: Forwards bytes to STT.

**Inputs**
- Binary audio frames (WebM/Opus or PCM) from the patient's browser.
- Spoken text strings from the Dialogue Engine.

**Outputs**
- Synthesized binary audio chunks (PCM) back to the browser.

**Dependencies**
- `fastapi.WebSocket`
- `DeepgramSTT` and `SarvamTTS` provider implementations.
- `DialogueGraph`.

**Common Failure Points**
- **Network Disconnects:** Mobile clients dropping connection abruptly (`WebSocketDisconnect`).
- **Provider Latency:** Slow responses from TTS or STT can cause unnatural conversational pauses.
- **State Persistence Failures:** If `ConversationStore.update(new_state)` fails, the dialogue engine will operate on stale state in the next turn, causing the bot to repeat questions.

**Design Decisions & Tradeoffs**
- **Strict Orchestration Layer:** The Pipeline does not know about clinical models or medical state; it only knows about `AudioChunk`, `TranscriptionResult`, and `SpeechRequest`. *Tradeoff:* Keeps the networking layer highly decoupled and testable, but requires a lot of dependency injection plumbing (Factories).
- **Concurrent Receive/Send Tasks:** The `WebSocketManager` uses `asyncio.wait` with `FIRST_COMPLETED`. *Tradeoff:* Ensures that if the STT connection drops, the whole session cleans up immediately, preventing zombie sockets.
