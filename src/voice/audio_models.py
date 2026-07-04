"""Shared data models for the voice subsystem.

This module defines all Pydantic models that flow between the voice subsystem
components: WebSocket Manager, Voice Pipeline, Deepgram STT, and Sarvam TTS.

Responsibilities:
  - Data validation and type safety.
  - Serialization contract between voice components.

This module MUST NOT contain:
  - Business logic or clinical reasoning.
  - Audio processing or codec operations.
  - Network or WebSocket calls.
  - Provider-specific implementation details.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


# --- 1. Enums ---


class VoiceSessionStatus(str, Enum):
    """Lifecycle states of a single WebSocket voice session."""

    CONNECTING = "CONNECTING"
    ACTIVE = "ACTIVE"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"


class TranscriptType(str, Enum):
    """Distinguishes Deepgram interim results from stable, final utterances."""

    PARTIAL = "PARTIAL"
    FINAL = "FINAL"


class AudioEncoding(str, Enum):
    """Supported audio encoding formats for inbound and outbound streams."""

    PCM16 = "PCM16"
    MP3 = "MP3"
    OGG_OPUS = "OGG_OPUS"


# --- 2. Audio Input ---


class AudioChunk(BaseModel):
    """A single binary audio frame received from the client over WebSocket.

    Carries raw PCM16 audio data forwarded directly to the STT provider.
    The backend does not interpret the audio payload.
    """

    data: bytes = Field(description="Raw audio payload bytes (PCM16, 16 kHz, mono).")
    sequence: int = Field(
        description="Monotonically increasing frame counter within the session."
    )
    session_id: UUID = Field(description="Voice session this chunk belongs to.")
    received_at: datetime = Field(
        description="Server-side timestamp when the frame arrived."
    )


# --- 3. Transcription ---


class TranscriptionResult(BaseModel):
    """A speech recognition result produced by the STT provider.

    Partial results are informational only and are never forwarded to the
    dialogue engine.  Only ``FINAL`` results trigger clinical reasoning.
    """

    session_id: UUID = Field(description="Voice session this result belongs to.")
    transcript: str = Field(description="Recognised text content of the utterance.")
    transcript_type: TranscriptType = Field(
        description="Whether this is an interim partial or a stable final transcript."
    )
    confidence: Optional[float] = Field(
        default=None,
        description="ASR confidence score in the range [0.0, 1.0], if provided by the STT service.",
    )
    speech_final: bool = Field(
        default=False,
        description="True when the STT provider has detected an end-of-utterance boundary.",
    )
    produced_at: datetime = Field(
        description="Timestamp at which the STT provider emitted this result."
    )


# --- 4. Speech Synthesis ---


class SpeechRequest(BaseModel):
    """A request to synthesize plain text into spoken audio.

    Passed from the Voice Pipeline to the TTS provider after the dialogue
    engine returns an assistant response.
    """

    session_id: UUID = Field(
        description="Voice session for which speech should be synthesized."
    )
    text: str = Field(description="Plain text to convert to speech.")
    language: str = Field(
        default="en",
        description="BCP-47 language code for synthesis (e.g. 'en', 'hi').",
    )


class SpeechResponse(BaseModel):
    """Synthesized audio returned by the TTS provider.

    Streamed chunk-by-chunk back to the client over WebSocket.  The consumer
    should begin playback as soon as the first chunk arrives.
    """

    session_id: UUID = Field(description="Voice session this audio belongs to.")
    audio_data: bytes = Field(description="Synthesized audio payload bytes.")
    encoding: AudioEncoding = Field(
        default=AudioEncoding.PCM16,
        description="Encoding of the audio payload.",
    )
    sample_rate: int = Field(
        default=22050,
        description="Sample rate of the synthesized audio in Hz.",
    )
    is_final: bool = Field(
        default=False,
        description="True when this is the last chunk for the current utterance.",
    )
    transcript: str = Field(
        default="",
        description="Recognized patient utterance that triggered this response. "
        "Set only on the first chunk of each turn; empty for subsequent chunks.",
    )
    session_summary: Optional[dict] = Field(
        default=None,
        description="Full medical_state dict serialized on the END_SESSION turn. "
        "Set only on the first chunk of the final farewell response; None otherwise.",
    )


# --- 5. Session State ---


class VoiceSessionState(BaseModel):
    """Streaming-related state for one active WebSocket voice session.

    Stores only transport and stream metadata.  Clinical conversation state
    (MedicalState, DialogueState, ValidationState) remains inside the
    dialogue engine and is never held here.
    """

    session_id: UUID = Field(description="Unique identifier for this voice session.")
    status: VoiceSessionStatus = Field(
        default=VoiceSessionStatus.CONNECTING,
        description="Current lifecycle status of the session.",
    )
    language: str = Field(
        default="en",
        description="BCP-47 language code negotiated at session start.",
    )
    is_speaking: bool = Field(
        default=False,
        description="True while the patient is actively speaking (voice activity detected).",
    )
    is_playing: bool = Field(
        default=False,
        description="True while synthesized audio is being streamed to the client.",
    )
    connected_at: datetime = Field(
        description="Timestamp when the WebSocket connection was established."
    )
    last_activity_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp of the most recent audio chunk or transcript event.",
    )
    audio_chunks_received: int = Field(
        default=0,
        description="Total number of binary audio frames received in this session.",
    )
    turns_completed: int = Field(
        default=0,
        description="Number of complete dialogue turns (final transcript → response) processed.",
    )
