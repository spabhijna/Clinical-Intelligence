# Voice Component Design

## Purpose

This document describes the internal design of the voice subsystem.

It defines:

- Module responsibilities
- Public interfaces
- Dependencies
- Lifecycle
- Design constraints

Implementation details are intentionally omitted.

---

# Package Structure

```
voice/
├── __init__.py
├── audio_models.py
├── protocols.py
├── audio_session.py
├── deepgram_stt.py
├── sarvam_tts.py
├── pipeline.py
└── websocket_manager.py
```

Each module has a single responsibility.

---

# Dependency Graph

```
WebSocketManager
        │
        ▼
VoicePipeline
   │     │
   │     ├────────► SpeechToText
   │     │
   │     ├────────► Dialogue Engine
   │     │
   │     └────────► TextToSpeech
   │
   ▼
AudioSession
```

Dependencies always point toward services.

No circular dependencies are permitted.

---

# audio_models.py

## Purpose

Defines shared models used across the voice subsystem.

These models represent:

- audio input
- transcription results
- synthesized speech
- session metadata

Responsibilities

- Data validation
- Type safety
- Serialization

Does Not

- Call external APIs
- Perform audio processing
- Maintain state

Used By

- STT
- TTS
- Pipeline
- WebSocket Manager

---

# protocols.py

## Purpose

Defines abstract interfaces for external speech providers.

Responsibilities

- Standardize STT interface
- Standardize TTS interface
- Hide provider-specific implementations

Benefits

- Easy testing
- Dependency injection
- Provider replacement

Implementations

```
SpeechToText

↑

DeepgramSTT
```

```
TextToSpeech

↑

SarvamTTS
```

The pipeline depends only on these interfaces.

---

# audio_session.py

## Purpose

Represents one active voice conversation.

Owns all streaming-related state.

Possible State

- session_id
- websocket
- STT stream
- connection status
- speech activity
- timestamps

Does Not Store

- MedicalState
- Clinical summary
- Conversation history

Those remain inside the backend.

Lifecycle

```
Create

↓

Active

↓

Closed

↓

Cleanup
```

---

# deepgram_stt.py

## Purpose

Provides streaming speech recognition.

Responsibilities

- Open Deepgram connection
- Send audio chunks
- Receive transcript events
- Detect final transcripts

Does Not

- Call dialogue engine
- Store sessions
- Generate responses

Public Interface

```
connect()

send_audio()

receive_transcript()

close()
```

---

# sarvam_tts.py

## Purpose

Provides streaming speech synthesis.

Responsibilities

- Accept assistant text
- Generate streaming audio
- Return audio chunks

Does Not

- Maintain session state
- Handle WebSockets

Public Interface

```
synthesize()

close()
```

---

# pipeline.py

## Purpose

Coordinates the complete speech workflow.

Pipeline

```
Audio

↓

Speech-to-Text

↓

Dialogue Engine

↓

Text-to-Speech

↓

Audio
```

Responsibilities

- Receive transcripts
- Invoke backend
- Forward responses
- Return synthesized audio

Does Not

- Manage WebSockets
- Store MedicalState
- Perform reasoning

This is purely an orchestration component.

---

# websocket_manager.py

## Purpose

Handles network communication.

Responsibilities

- Accept connections
- Create AudioSession
- Receive binary frames
- Forward audio
- Stream synthesized speech
- Handle disconnects

Does Not

- Process speech
- Generate responses
- Call LLMs directly

---

# Interaction Sequence

```
Client

↓

WebSocketManager

↓

VoicePipeline

↓

Deepgram STT

↓

Transcript

↓

Dialogue Engine

↓

Assistant Text

↓

Sarvam TTS

↓

WebSocketManager

↓

Client
```

---

# Error Ownership

| Component | Responsible For |
|------------|-----------------|
| WebSocketManager | Connection errors |
| DeepgramSTT | Speech recognition errors |
| SarvamTTS | Speech synthesis errors |
| VoicePipeline | Workflow coordination |
| AudioSession | Resource cleanup |

Errors should not propagate beyond their owning layer unless recovery is impossible.

---

# Design Constraints

## Single Responsibility

Every module performs exactly one role.

---

## Dependency Injection

Speech providers are injected into the pipeline.

---

## Stateless Services

STT and TTS wrappers remain stateless.

---

## Session Isolation

Every client owns an independent AudioSession.

No shared mutable state exists between sessions.

---

## Backend Isolation

The backend remains unaware of:

- audio
- WebSockets
- streaming
- speech providers

The dialogue engine exposes only a text interface.

---

# Implementation Order

Modules should be implemented in the following sequence:

1. audio_models.py
2. protocols.py
3. audio_session.py
4. deepgram_stt.py
5. sarvam_tts.py
6. pipeline.py
7. websocket_manager.py

Each module should be independently testable before integrating with the next.