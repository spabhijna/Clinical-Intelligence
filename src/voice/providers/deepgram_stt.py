"""Deepgram Speech-to-Text provider wrapper.

This module implements the SpeechToText protocol using the Deepgram Python SDK.
It completely hides Deepgram-specific details and models from the rest of the
project, converting raw streaming audio into standardized TranscriptionResult objects.

Responsibilities:
  - Initialize the Deepgram client and authenticate.
  - Open a streaming connection using LiveOptions.
  - Pipe inbound audio chunks to Deepgram.
  - Process Transcript events (handling both interim and final results).
  - Close resources cleanly.
"""

import asyncio
import contextlib
import logging
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

try:
    from deepgram import AsyncDeepgramClient
    from deepgram.core.events import EventType
    from deepgram.core import ApiError as DeepgramError
except ImportError:
    # Graceful fallback for Deepgram SDK structural changes
    AsyncDeepgramClient = None  # type: ignore
    EventType = None  # type: ignore
    DeepgramError = Exception  # type: ignore

from src.core.config import settings
from ..audio_models import AudioChunk, TranscriptionResult, TranscriptType
from ..protocols import SpeechToText

logger = logging.getLogger(__name__)

# Module-level constants
MSG_TYPE_TURN_INFO = "TurnInfo"
EVENT_END_OF_TURN = "EndOfTurn"
EVENT_UPDATE = "Update"

# Transcription queue capacity limit to prevent unbounded memory usage
QUEUE_MAX_SIZE = 100


class DeepgramSTTError(Exception):
    """Raised when the Deepgram STT provider encounters an unrecoverable error."""

    pass


class DeepgramSTT(SpeechToText):
    """Deepgram implementation of the SpeechToText streaming protocol.

    Converts streaming PCM16 audio chunks into TranscriptionResult objects
    using Deepgram's live streaming API.
    """

    def __init__(self, language: str = "en") -> None:
        """Initialize the Deepgram client wrapper."""
        self._language = language
        if AsyncDeepgramClient is None:
            raise DeepgramSTTError("Deepgram SDK is not installed or failed to import.")

        if not settings.DEEPGRAM_API_KEY:
            raise DeepgramSTTError("DEEPGRAM_API_KEY is not set in the environment.")

        try:
            self._client: Optional[AsyncDeepgramClient] = AsyncDeepgramClient(
                api_key=settings.DEEPGRAM_API_KEY
            )
        except Exception as exc:
            raise DeepgramSTTError(
                f"Failed to initialize Deepgram client: {exc}"
            ) from exc

        self._connection = None
        self._queue: asyncio.Queue[Optional[TranscriptionResult]] = asyncio.Queue(
            maxsize=QUEUE_MAX_SIZE
        )
        self._session_id = None
        self._is_closed = False
        self._exit_stack = contextlib.AsyncExitStack()
        self._listener_task: Optional[asyncio.Task] = None

    async def connect(self) -> None:
        """Establish the WebSocket connection to the Deepgram streaming service.

        Raises:
            DeepgramSTTError: If the connection cannot be established or authentication fails.
        """
        if self._connection is not None:
            return

        # Fetch settings with fallback defaults
        model = getattr(settings, "DEEPGRAM_MODEL", "nova-2")
        
        # Deepgram prefers base language codes for Indic languages
        if self._language.startswith("hi"):
            dg_lang = "hi"
        elif self._language.startswith("kn"):
            dg_lang = "kn"
        else:
            dg_lang = "en-US" if self._language.startswith("en") else self._language
            
        # Override to nova-3 for multilingual support, as flux-general-en is English only
        # nova-3 is required for Kannada (kn).
        if dg_lang != "en-US":
            model = "nova-3"

        encoding = getattr(settings, "DEEPGRAM_ENCODING", "linear16")
        sample_rate = getattr(settings, "DEEPGRAM_SAMPLE_RATE", 16000)
        eot_threshold = getattr(settings, "DEEPGRAM_EOT_THRESHOLD", 1000)

        connect_kwargs = {
            "model": model,
            "encoding": encoding,
            "sample_rate": sample_rate,
            "endpointing": str(eot_threshold),
            "language": dg_lang,
        }
        logger.info(f"Connecting to Deepgram with kwargs: {connect_kwargs}")

        try:
            # Enter the streaming context manager and store the connection reference
            self._connection = await self._exit_stack.enter_async_context(
                self._client.listen.v1.connect(**connect_kwargs)
            )

            # Register connection callback handlers
            self._connection.on(EventType.MESSAGE, self._on_message)
            self._connection.on(EventType.ERROR, self._on_error)
            self._connection.on(EventType.CLOSE, self._on_close)

            # Spawn the background listening task
            self._listener_task = asyncio.create_task(
                self._connection.start_listening()
            )
            
            # Start keepalive to prevent 10-second timeout when idle
            self._keepalive_task = asyncio.create_task(self._keepalive_loop())

            logger.info("Connection opened [Session ID: %s].", self._session_id)

        except DeepgramError as exc:
            logger.error(
                "Deepgram SDK error during connect [Session ID: %s] [Component: DeepgramSTT]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise DeepgramSTTError(
                f"Deepgram SDK error during connect [Session ID: {self._session_id}]: {exc}"
            ) from exc
        except Exception as exc:
            logger.error(
                "Failed to connect to Deepgram [Session ID: %s] [Component: DeepgramSTT]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise DeepgramSTTError(
                f"Failed to connect to Deepgram [Session ID: {self._session_id}]: {exc}"
            ) from exc

    async def send_audio(self, chunk: AudioChunk) -> None:
        """Forward a raw audio frame to the Deepgram service.

        Args:
            chunk: The raw PCM16 audio frame to send.

        Raises:
            DeepgramSTTError: If the audio cannot be delivered.
        """
        if self._is_closed or self._connection is None:
            logger.warning(
                "Attempted to send audio to a closed Deepgram connection [Session ID: %s].",
                self._session_id,
            )
            return

        # Capture the session_id from the first audio chunk so we can embed it
        # in the TranscriptionResult objects yielded back to the pipeline.
        if self._session_id is None:
            self._session_id = chunk.session_id

        try:
            await self._connection.send_media(chunk.data)
            logger.info("Audio chunk sent [Session ID: %s].", self._session_id)
        except Exception as exc:
            logger.error(
                "Failed to send audio to Deepgram [Session ID: %s] [Component: DeepgramSTT]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise DeepgramSTTError(
                f"Failed to send audio to Deepgram [Session ID: {self._session_id}]: {exc}"
            ) from exc

    async def receive_transcript(self) -> AsyncIterator[TranscriptionResult]:
        """Yield transcript events as they arrive from Deepgram.

        Returns:
            An async iterator yielding TranscriptionResult objects.
        """
        while not self._is_closed:
            result = await self._queue.get()
            if result is None:
                # A None value in the queue signals that the stream has closed
                break
            yield result

    async def _keepalive_loop(self) -> None:
        """Periodically send KeepAlive to Deepgram to prevent the 10-second idle timeout."""
        try:
            while not self._is_closed and self._connection:
                await asyncio.sleep(3)
                if not self._is_closed and self._connection:
                    try:
                        if hasattr(self._connection, "keep_alive"):
                            await self._connection.keep_alive()
                        elif hasattr(self._connection, "send_keep_alive"):
                            await self._connection.send_keep_alive()
                        else:
                            import json
                            await self._connection.send(json.dumps({"type": "KeepAlive"}))
                        logger.debug("Sent KeepAlive to Deepgram [Session ID: %s]", self._session_id)
                    except Exception as e:
                        logger.warning(f"Error sending Deepgram KeepAlive: {e}")
        except asyncio.CancelledError:
            pass

    async def close(self) -> None:
        """Close the Deepgram stream and release resources cleanly."""
        if self._is_closed:
            return

        self._is_closed = True
        logger.info("Closing Deepgram STT stream [Session ID: %s]...", self._session_id)

        # Cancel the listener background task
        if self._listener_task is not None:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
            self._listener_task = None
            
        if hasattr(self, '_keepalive_task') and self._keepalive_task is not None:
            self._keepalive_task.cancel()
            try:
                await self._keepalive_task
            except asyncio.CancelledError:
                pass
            self._keepalive_task = None

        # Cleanly shut down the websocket client
        if self._connection is not None:
            try:
                await self._connection.send_close_stream()
            except Exception as exc:
                logger.error(
                    "Error closing Deepgram connection [Session ID: %s] [Component: DeepgramSTT]: %s",
                    self._session_id,
                    exc,
                    exc_info=True,
                )
            self._connection = None

        # Close all active contexts managed in the exit stack
        await self._exit_stack.aclose()

        # Unblock the receive_transcript iterator with a single sentinel None value
        try:
            self._queue.put_nowait(None)
        except asyncio.QueueFull:
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
            self._queue.put_nowait(None)

        self._client = None
        logger.info("Connection closed [Session ID: %s].", self._session_id)

    # --- Callbacks ---

    async def _on_message(self, *args, **kwargs) -> None:
        """Process incoming Transcript events from Deepgram."""
        if self._is_closed:
            return

        try:
            # Emitted message is the first argument
            msg = args[0]

            if isinstance(msg, dict):
                logger.info(f"Deepgram raw dict: {msg}")
                msg_type = msg.get("type")
                transcript = msg.get("transcript")
                event = msg.get("event")
                end_of_turn_confidence = msg.get("end_of_turn_confidence")
            else:
                logger.info(f"Deepgram raw obj: {msg}")
                msg_type = getattr(msg, "type", None)
                transcript = getattr(msg, "transcript", None)
                event = getattr(msg, "event", None)
                end_of_turn_confidence = getattr(msg, "end_of_turn_confidence", None)

            if msg_type in (MSG_TYPE_TURN_INFO, "Results", "Metadata"):
                
                # In V1, transcript is inside channel.alternatives
                if msg_type == "Results" and not transcript:
                    try:
                        # Helper to safely get from either dict or object
                        def _get(obj, key, default=None):
                            if isinstance(obj, dict):
                                return obj.get(key, default)
                            return getattr(obj, key, default)

                        channel = _get(msg, "channel")
                        alts = _get(channel, "alternatives") if channel else None
                        if alts and len(alts) > 0:
                            transcript = _get(alts[0], "transcript", "")
                        
                        is_final = _get(msg, "is_final", False) or _get(msg, "speech_final", False)
                        event = EVENT_END_OF_TURN if is_final else None
                    except Exception as e:
                        logger.error(f"Error extracting V1 transcript: {e}")
                        
                if not transcript or not transcript.strip():
                    return

                if self._session_id is None:
                    logger.warning("Received transcript before any audio chunks.")
                    return

                is_final = event == EVENT_END_OF_TURN
                transcript_type = (
                    TranscriptType.FINAL if is_final else TranscriptType.PARTIAL
                )

                if is_final:
                    logger.info("Final transcript [Session ID: %s].", self._session_id)
                else:
                    logger.info(
                        "Partial transcript [Session ID: %s].", self._session_id
                    )

                tx_result = TranscriptionResult(
                    session_id=self._session_id,
                    transcript=transcript,
                    transcript_type=transcript_type,
                    confidence=float(end_of_turn_confidence)
                    if end_of_turn_confidence is not None
                    else None,
                    speech_final=is_final,
                    produced_at=datetime.now(timezone.utc),
                )

                try:
                    self._queue.put_nowait(tx_result)
                except asyncio.QueueFull:
                    logger.warning(
                        "Transcription queue full [Session ID: %s]. Dropping transcript.",
                        self._session_id,
                    )

        except Exception as exc:
            logger.error(
                "Unexpected error in transcript callback [Session ID: %s] [Component: DeepgramSTT]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )

    async def _on_error(self, *args, **kwargs) -> None:
        """Process incoming Error events from Deepgram."""
        error = args[0]
        logger.error(
            "Deepgram streaming error [Session ID: %s] [Component: DeepgramSTT]: %s",
            self._session_id,
            error,
        )
        if not self._is_closed:
            await self.close()

    async def _on_close(self, *args, **kwargs) -> None:
        """Process incoming Close events from Deepgram."""
        logger.debug(
            "Deepgram connection closed by remote [Session ID: %s].", self._session_id
        )
        if not self._is_closed:
            await self.close()
