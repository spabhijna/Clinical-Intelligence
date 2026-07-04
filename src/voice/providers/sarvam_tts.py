"""Sarvam AI Text-to-Speech provider wrapper.

This module implements the TextToSpeech protocol using the Sarvam AI Python SDK.
It completely hides Sarvam-specific details and models from the rest of the
project, converting project-agnostic SpeechRequest objects into streaming
SpeechResponse chunks.

Responsibilities:
  - Initialize the Sarvam AI client and authenticate.
  - Establish short-lived streaming connections for text-to-speech conversion.
  - Translate text requests into streaming configuration parameters.
  - Process base64-encoded audio responses into raw binary AudioChunks.
  - Detect and propagate the final chunk event to complete the stream.
  - Handle provider-specific API exceptions.
"""

import base64
import logging
from typing import AsyncIterator, Optional

try:
    from sarvamai import AsyncSarvamAI
except ImportError:
    # Graceful fallback for environments where the SDK isn't installed yet
    AsyncSarvamAI = None  # type: ignore

from src.core.config import settings
from ..audio_models import AudioEncoding, SpeechRequest, SpeechResponse
from ..protocols import TextToSpeech

logger = logging.getLogger(__name__)

# Module-level constants to remove magic strings
MSG_TYPE_AUDIO = "audio"
MSG_TYPE_EVENT = "event"
MSG_TYPE_ERROR = "error"
EVENT_TYPE_FINAL = "final"
CODEC_LINEAR16 = "linear16"

# Centralized language mapping
DEFAULT_LANGUAGE = "en-IN"
LANGUAGE_MAP = {
    "hi": "hi-IN",
    "en": "en-IN",
    "kn": "kn-IN",
    "te": "te-IN",
    "ta": "ta-IN",
    "ml": "ml-IN",
    "mr": "mr-IN",
    "bn": "bn-IN",
    "gu": "gu-IN",
}


class SarvamTTSError(Exception):
    """Raised when the Sarvam TTS provider encounters an unrecoverable error."""

    pass


class SarvamTTS(TextToSpeech):
    """Sarvam AI implementation of the TextToSpeech protocol.

    Synthesizes streaming PCM16 audio chunks from text requests using
    the Sarvam live streaming WebSockets API.
    """

    def __init__(self) -> None:
        """Initialize the Sarvam TTS client wrapper."""
        if AsyncSarvamAI is None:
            raise SarvamTTSError("sarvamai SDK is not installed or failed to import.")

        if not settings.SARVAM_API_KEY:
            raise SarvamTTSError("SARVAM_API_KEY is not set in the environment.")

        try:
            self._client: Optional[AsyncSarvamAI] = AsyncSarvamAI(
                api_subscription_key=settings.SARVAM_API_KEY
            )
        except Exception as exc:
            raise SarvamTTSError(
                f"Failed to initialize Sarvam AI client: {exc}"
            ) from exc

        self._is_closed = False

    async def synthesize(self, request: SpeechRequest) -> AsyncIterator[SpeechResponse]:
        """Convert plain text into streamed synthesized audio chunks.

        Opens a short-lived WebSocket stream to Sarvam AI, sends the
        configuration and text, and yields binary audio chunks as they arrive.

        Args:
            request: The text and language context for synthesis.

        Returns:
            An async iterator yielding SpeechResponse objects.
            The final chunk will have `is_final=True`.

        Raises:
            SarvamTTSError: If synthesis fails or the stream is interrupted.
        """
        if self._is_closed or self._client is None:
            raise SarvamTTSError("Cannot synthesize audio. The TTS provider is closed.")

        # Safe language normalization and mapping
        lang_val = request.language
        if not lang_val:
            lang = DEFAULT_LANGUAGE
        else:
            lang_str = str(lang_val).strip().lower()
            if "hindi" in lang_str:
                lang = "hi-IN"
            else:
                lang = LANGUAGE_MAP.get(lang_str, lang_val)

        # Retrieve provider configurations from settings with defaults if not present
        model = getattr(settings, "SARVAM_MODEL", "bulbul:v3")
        speaker = getattr(settings, "SARVAM_SPEAKER", "anushka")
        sample_rate = getattr(settings, "SARVAM_SAMPLE_RATE", 16000)

        logger.info("Synthesis started [Session ID: %s].", request.session_id)

        try:
            # We use an async context manager per utterance to ensure resources
            # are cleaned up as soon as synthesis finishes.
            async with self._client.text_to_speech_streaming.connect(
                model=model,
                send_completion_event=True,
            ) as ws:
                # Configure the stream format and speaker
                await ws.configure(
                    target_language_code=lang,
                    speaker=speaker,
                    output_audio_codec=CODEC_LINEAR16,
                    speech_sample_rate=sample_rate,
                )

                # Submit the text for conversion and signal completion
                await ws.convert(text=request.text)
                await ws.flush()

                # Process the streaming response events using direct attribute access
                async for msg in ws:
                    if self._is_closed:
                        break

                    msg_type = msg.type

                    if msg_type == MSG_TYPE_AUDIO:
                        # Audio payloads are returned as base64-encoded strings
                        audio_b64 = msg.data.audio
                        if audio_b64:
                            try:
                                audio_bytes = base64.b64decode(audio_b64)
                            except (ValueError, TypeError) as dec_err:
                                logger.error(
                                    "Failed to decode base64 audio payload [Session ID: %s] [Component: SarvamTTS]: %s",
                                    request.session_id,
                                    dec_err,
                                    exc_info=True,
                                )
                                raise SarvamTTSError(
                                    f"Failed to decode base64 audio payload [Session ID: {request.session_id}]: {dec_err}"
                                ) from dec_err

                            logger.info(
                                "Audio chunk received [Session ID: %s].",
                                request.session_id,
                            )
                            yield SpeechResponse(
                                session_id=request.session_id,
                                audio_data=audio_bytes,
                                encoding=AudioEncoding.PCM16,
                                sample_rate=sample_rate,
                                is_final=False,
                            )

                    elif msg_type == MSG_TYPE_EVENT:
                        # Detect the designated 'final' event signaling completion
                        if msg.data.event_type == EVENT_TYPE_FINAL:
                            logger.info(
                                "Synthesis completed [Session ID: %s].",
                                request.session_id,
                            )
                            yield SpeechResponse(
                                session_id=request.session_id,
                                audio_data=b"",
                                encoding=AudioEncoding.PCM16,
                                sample_rate=sample_rate,
                                is_final=True,
                            )
                            break

                    elif msg_type == MSG_TYPE_ERROR:
                        error_details = msg.data.message
                        raise SarvamTTSError(
                            f"Sarvam AI API error [Session ID: {request.session_id}]: {error_details}"
                        )

        except SarvamTTSError:
            raise
        except Exception as exc:
            logger.error(
                "Error during Sarvam synthesis stream [Session ID: %s] [Component: SarvamTTS]: %s",
                request.session_id,
                exc,
                exc_info=True,
            )
            raise SarvamTTSError(
                f"Failed to stream synthesized speech [Session ID: {request.session_id}]: {exc}"
            ) from exc

    async def close(self) -> None:
        """Release any resources held by the TTS provider.

        Note: The Sarvam TTS wrapper creates short-lived WebSocket connections
        per utterance in `synthesize()`, so there are no long-lived resources
        to explicitly tear down here. We just mark the instance as closed and
        release the client reference.
        """
        if self._is_closed:
            return

        self._is_closed = True
        self._client = None
        logger.info("Sarvam TTS provider closed.")
