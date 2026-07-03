"""Abstract interfaces for voice subsystem speech providers.

This module decouples the Voice Pipeline from concrete STT and TTS
implementations.  The pipeline imports only from this module — it has no
knowledge of Deepgram, Sarvam, or any other provider SDK.

Responsibilities:
  - Define the ``SpeechToText`` interface for streaming speech recognition.
  - Define the ``TextToSpeech`` interface for speech synthesis.

This module MUST NOT contain:
  - Implementation logic or API calls.
  - Networking or WebSocket code.
  - Deepgram or Sarvam SDK imports.
  - Configuration or provider-specific arguments.
  - Business logic or clinical reasoning.
"""

from abc import ABC, abstractmethod
from typing import AsyncIterator

from .audio_models import AudioChunk, SpeechRequest, SpeechResponse, TranscriptionResult


# --- 1. Speech-to-Text Interface ---


class SpeechToText(ABC):
    """Provider-agnostic interface for streaming speech recognition.

    Implementations
    ---------------
    - ``voice.deepgram_stt.DeepgramSTT``

    Contract
    --------
    - Implementations MUST be async-safe.
    - Implementations MUST remain stateless across sessions.  Per-session
      state is owned by ``AudioSession``, not the provider.
    - ``receive_transcript`` MUST yield results as they arrive, without
      buffering the full response.
    - Implementations MUST raise provider-specific exceptions on unrecoverable
      errors; the caller (pipeline) is responsible for handling them.
    """

    @abstractmethod
    async def connect(self) -> None:
        """Open the streaming connection to the speech recognition service.

        Must be called once before ``send_audio`` or ``receive_transcript``.

        Raises:
            Exception: If the connection cannot be established.
        """

    @abstractmethod
    async def send_audio(self, chunk: AudioChunk) -> None:
        """Forward a raw audio frame to the speech recognition service.

        The pipeline calls this for every binary frame received from the
        client.  The provider streams the data without buffering.

        Args:
            chunk: A single PCM16 audio frame from ``audio_models.AudioChunk``.

        Raises:
            Exception: If the audio cannot be delivered to the provider.
        """

    @abstractmethod
    def receive_transcript(self) -> AsyncIterator[TranscriptionResult]:
        """Yield transcript events as they arrive from the recognition service.

        The pipeline iterates this to receive both partial and final
        transcripts.  Only ``FINAL`` results are forwarded to the dialogue
        engine; the pipeline is responsible for that filtering.

        Returns:
            An async iterator of ``TranscriptionResult`` objects.

        Raises:
            Exception: If the transcript stream encounters an unrecoverable
                error.
        """

    @abstractmethod
    async def close(self) -> None:
        """Close the speech recognition stream and release associated resources.

        Called when the WebSocket disconnects or the session ends.  Idempotent:
        calling ``close`` on an already-closed stream must not raise.
        """


# --- 2. Text-to-Speech Interface ---


class TextToSpeech(ABC):
    """Provider-agnostic interface for streaming speech synthesis.

    Implementations
    ---------------
    - ``voice.sarvam_tts.SarvamTTS``

    Contract
    --------
    - Implementations MUST be async-safe.
    - Implementations MUST remain stateless across requests.
    - ``synthesize`` MUST yield audio chunks as they are generated, enabling
      the client to begin playback before synthesis is complete.
    - Implementations MUST raise provider-specific exceptions on failure;
      the caller (pipeline) is responsible for handling them.
    """

    @abstractmethod
    def synthesize(self, request: SpeechRequest) -> AsyncIterator[SpeechResponse]:
        """Convert plain text to streamed synthesized audio.

        The pipeline passes the assistant's text response here and streams
        each returned audio chunk back to the client over WebSocket.

        Args:
            request: A ``SpeechRequest`` containing the text and language.

        Returns:
            An async iterator of ``SpeechResponse`` chunks.  The final chunk
            will have ``is_final=True``.

        Raises:
            Exception: If synthesis fails or the provider is unreachable.
        """

    @abstractmethod
    async def close(self) -> None:
        """Release any resources held by the TTS provider client.

        Called during session teardown.  Idempotent: calling ``close`` on an
        already-closed client must not raise.
        """
