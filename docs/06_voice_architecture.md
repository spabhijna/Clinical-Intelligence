# 06_voice_architecture.md

# Voice Architecture

## 1. Purpose

The Voice Layer enables real-time speech interaction with the existing Pre-Visit AI dialogue engine.

It acts solely as a transport and orchestration layer between the client and the backend. All clinical reasoning, information extraction, validation, and response generation remain within the existing dialogue engine.

The voice subsystem does **not** contain business logic.

---

## 2. Summary

The voice subsystem is a thin orchestration layer built on top of the existing dialogue engine.

It converts:

Speech → Text → Existing Backend → Text → Speech

without introducing any new business logic.

---

## 3. Goals

The voice layer is responsible for:

* Receiving streaming audio from the client
* Converting speech to text
* Passing transcripts to the dialogue engine
* Converting generated responses back to speech
* Streaming synthesized audio back to the client
* Managing WebSocket connections and session lifecycle

---

## 4. Non-Goals

The voice layer is **not** responsible for:

* Medical reasoning
* Clinical validation
* State updates
* Information extraction
* Summary generation
* Red flag detection
* Conversation policy

These responsibilities remain in the dialogue engine.

---

## 5. Design Principles

### Separation of Concerns

Each module has one responsibility.

### Dependency Injection

External services are injected into the pipeline.

This allows replacement of:

* STT providers
* TTS providers
* Dialogue implementations

without changing orchestration logic.

### Stateless Services

Deepgram and Sarvam wrappers should remain stateless.

Per-conversation information belongs in the Audio Session.

### Backend Isolation

The existing backend remains unaware of:

* WebSockets
* Audio streaming
* Speech providers

Voice acts as an adapter over the existing text-based interface.

---

## 6. High-Level Architecture

```text
        ┌──────────────────────────┐
        │ Browser / Mobile Client  │
        └─────────────┬────────────┘
                      │
                Audio Stream
                      ▼
        ┌──────────────────────────┐
        │    WebSocket Manager     │
        └─────────────┬────────────┘
                      │
                      ▼
        ┌──────────────────────────┐
        │      Voice Pipeline      │
        ├──────────────────────────┤
        │ Deepgram STT             │
        │ Dialogue Graph           │
        │ Sarvam TTS               │
        └─────────────┬────────────┘
                      │
                Audio Stream
                      ▼
        ┌──────────────────────────┐
        │ Browser / Mobile Client  │
        └──────────────────────────┘

```

---

## 7. Layer Responsibilities

### 7.1 Client

Responsible for:

* Recording microphone audio
* Sending audio chunks over WebSocket
* Playing returned audio
* Maintaining WebSocket connection

The client has no knowledge of clinical workflows.

### 7.2 WebSocket Manager

Responsible for:

* Accepting connections
* Creating voice sessions
* Receiving audio chunks
* Sending synthesized audio
* Detecting disconnects
* Cleaning up resources

The WebSocket manager does not process audio.

### 7.3 Voice Pipeline

The Voice Pipeline orchestrates the complete streaming workflow.

Responsibilities include:

* Receiving audio chunks
* Forwarding audio to Deepgram
* Receiving completed transcripts
* Invoking the dialogue engine
* Forwarding generated responses to Sarvam
* Returning synthesized audio

The pipeline contains no clinical decision-making.

### 7.4 Deepgram STT

Responsible only for:

* Streaming speech recognition
* Partial transcript events
* Final transcript events
* Speech endpoint detection

No conversation state is maintained.

### 7.5 Dialogue Engine

The dialogue engine remains unchanged.

Input:

* Session ID
* User transcript

Output:

* Assistant response
* Updated conversation state

The voice layer treats the dialogue engine as a black box.

### 7.6 Sarvam TTS

Responsible only for:

* Speech synthesis
* Streaming audio generation

It receives plain text and produces audio.

### 7.7 Audio Session

Each connected client owns a single Audio Session.

The session stores streaming-related state such as:

* Session ID
* WebSocket connection
* STT stream
* Current audio buffers
* Voice activity status

Clinical conversation state is not stored here.

---

## 8. Processing Flow

```text
Audio Input
    │
    ▼
WebSocket
    │
    ▼
Voice Pipeline
    │
    ▼
Deepgram STT
    │
    ▼
Transcript
    │
    ▼
Dialogue Engine
    │
    ▼
Assistant Text
    │
    ▼
Sarvam TTS
    │
    ▼
Audio Output

```

---

## 9. Dependency Direction

```text
WebSocket Manager
    │
    ▼
Voice Pipeline
    │
    ├────────► Deepgram STT
    │
    ├────────► Dialogue Engine
    │
    └────────► Sarvam TTS

```

Dependencies always point inward toward services.

The dialogue engine has no dependency on voice components.

---

## 10. Package Structure

```text
voice/
├── audio_models.py
├── protocols.py
├── deepgram_stt.py
├── sarvam_tts.py
├── pipeline.py
├── websocket_manager.py
├── audio_session.py

```

---

