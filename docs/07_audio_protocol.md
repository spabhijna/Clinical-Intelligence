# Audio Protocol

## Purpose

This document defines the communication protocol between the client and the backend voice services.

It specifies:

- Audio format
- WebSocket message types
- Streaming lifecycle
- Transcript events
- Speech synthesis events

The protocol is independent of any frontend implementation.

---

# Communication Overview

```
Client

↓

WebSocket

↓

Voice Backend

↓

Deepgram STT

↓

Dialogue Engine

↓

Sarvam TTS

↓

Client
```

---

# Connection Lifecycle

```
CONNECT

↓

Initialize Audio Session

↓

Receive Audio Chunks

↓

Generate Transcript

↓

Dialogue Processing

↓

Speech Synthesis

↓

Send Audio

↓

Repeat

↓

DISCONNECT

↓

Cleanup Resources
```

Each WebSocket connection owns one Audio Session.

---

# Audio Format

Client audio must use:

| Property | Value |
|----------|-------|
| Encoding | PCM16 |
| Sample Rate | 16 kHz |
| Channels | Mono |
| Bit Depth | 16-bit |
| Streaming | Yes |

This matches Deepgram streaming requirements.

---

# Incoming Messages

The client sends audio frames continuously.

Example:

```
Audio Chunk

↓

Binary Frame

↓

WebSocket

↓

Backend
```

The backend does not interpret the audio directly.

Audio is forwarded to the Speech-to-Text service.

---

# Speech Recognition

Deepgram produces two types of transcript events.

## Partial Transcript

Example

```
"I have pain in my..."
```

Characteristics:

- Incomplete
- May change
- Not sent to Dialogue Engine

Partial transcripts exist only to improve responsiveness.

---

## Final Transcript

Example

```
"I have pain in my chest since yesterday."
```

Characteristics:

- Stable
- Complete utterance
- Sent to Dialogue Engine

Only final transcripts trigger backend reasoning.

---

# Dialogue Processing

The Voice Layer invokes the existing dialogue engine using:

Input

```
session_id
user_text
```

Output

```
assistant_text
```

The voice layer does not inspect or modify medical state.

---

# Speech Synthesis

The generated response is sent to Sarvam.

Input

```
assistant_text
```

Output

```
streaming audio
```

The resulting audio is streamed back to the client.

---

# Outgoing Messages

The backend streams synthesized audio immediately.

```
Assistant Text

↓

Sarvam

↓

Audio Chunks

↓

WebSocket

↓

Client Playback
```

Playback should begin before the complete response is generated whenever supported.

---

# Processing Sequence

```
Audio Chunk

↓

Deepgram

↓

Partial Transcript

↓

Ignore

↓

Final Transcript

↓

Dialogue Engine

↓

Assistant Text

↓

Sarvam

↓

Audio Output
```

---

# Error Handling

## STT Failure

- Stop current recognition
- Notify client
- Continue session if possible

---

## TTS Failure

- Return error event
- Allow next user utterance

---

## WebSocket Disconnect

- Close STT stream
- Release session resources
- Remove Audio Session

---

# Session Termination

A session ends when:

- Client disconnects
- Server closes connection
- Fatal streaming error occurs

All associated resources must be cleaned up.

---

# Protocol Principles

- Audio streams continuously.
- Dialogue processing occurs only on final transcripts.
- One active Audio Session per WebSocket connection.
- Audio is never persisted.
- Clinical state remains inside the dialogue engine.