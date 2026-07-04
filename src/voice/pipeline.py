"""Voice Pipeline — orchestration layer for the streaming voice workflow.

This module coordinates the complete real-time voice turn:

  AudioChunk → SpeechToText → Dialogue Engine → TextToSpeech → SpeechResponse

It is a pure orchestration component.

This module MUST NOT contain:
  - Clinical reasoning or medical knowledge.
  - Audio processing or codec logic.
  - Provider-specific SDK imports (Deepgram, Sarvam, etc.).
  - Direct modification of MedicalState or DialogueState.
  - WebSocket networking code.

Dependencies are injected; the pipeline depends only on protocols and interfaces.
"""

import logging
from datetime import datetime, timezone
from typing import AsyncIterator, Optional, Tuple
from uuid import UUID

from ..core.models import ConversationState, PatientMessage
from ..engine.graph import DialogueGraph
from ..engine.reasoning import ActionIntent
from ..services.conversation_store import ConversationStore
from .audio_models import (
    AudioChunk,
    SpeechRequest,
    SpeechResponse,
    TranscriptType,
    TranscriptionResult,
)
from .protocols import SpeechToText, TextToSpeech

logger = logging.getLogger(__name__)


class VoicePipelineError(Exception):
    """Raised when the pipeline encounters an unrecoverable coordination failure."""

    pass


class VoicePipeline:
    """Orchestrates the real-time voice intake workflow.

    Coordinates the following sequence per utterance:

    1. Receive ``AudioChunk`` from the WebSocket manager.
    2. Forward the chunk to the ``SpeechToText`` provider.
    3. Iterate transcript events; discard ``PARTIAL`` results.
    4. On a ``FINAL`` transcript, invoke the ``DialogueGraph``.
    5. Persist the updated ``ConversationState`` via the ``ConversationStore``.
    6. Build a ``SpeechRequest`` from the spoken response text.
    7. Yield ``SpeechResponse`` chunks from the ``TextToSpeech`` provider.

    The pipeline performs no business logic, medical reasoning, or state
    validation. Those responsibilities belong exclusively to ``DialogueGraph``.

    Example usage::

        pipeline = VoicePipeline(
            stt=DeepgramSTT(),
            tts=SarvamTTS(),
            dialogue=graph,
            store=conversation_store,
            session_id=session_id,
        )
        await pipeline.start()
        await pipeline.send_audio(chunk)
        async for response_chunk in pipeline.receive():
            await websocket.send_bytes(response_chunk.audio_data)
        await pipeline.stop()
    """

    def __init__(
        self,
        stt: SpeechToText,
        tts: TextToSpeech,
        dialogue: DialogueGraph,
        store: ConversationStore,
        session_id: UUID,
        language: str = "en",
    ) -> None:
        """Initialise the pipeline with all required dependencies.

        Args:
            stt: The speech recognition provider (implements ``SpeechToText``).
            tts: The speech synthesis provider (implements ``TextToSpeech``).
            dialogue: The dialogue graph that produces spoken responses.
            store: The conversation state store used to persist turn results.
            session_id: The voice session UUID, used for logging and model construction.
            language: The BCP-47 language code for the current session.
        """
        self._stt: SpeechToText = stt
        self._tts: TextToSpeech = tts
        self._dialogue: DialogueGraph = dialogue
        self._store: ConversationStore = store
        self._session_id: UUID = session_id
        self._language: str = language

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Open the STT streaming connection.

        Must be called once before ``send_audio``.

        Raises:
            VoicePipelineError: If the STT connection cannot be established.
        """
        try:
            await self._stt.connect()
            logger.info("VoicePipeline started [Session ID: %s].", self._session_id)
        except Exception as exc:
            logger.error(
                "Failed to start STT connection [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise VoicePipelineError(
                f"Failed to start STT connection [Session ID: {self._session_id}]: {exc}"
            ) from exc

    async def send_audio(self, chunk: AudioChunk) -> None:
        """Forward a raw audio frame to the STT provider.

        Args:
            chunk: A single binary audio frame from the client.

        Raises:
            VoicePipelineError: If the audio cannot be delivered to the STT provider.
        """
        try:
            await self._stt.send_audio(chunk)
            logger.info("Audio forwarded to STT [Session ID: %s].", self._session_id)
        except Exception as exc:
            logger.error(
                "Failed to deliver audio to STT [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise VoicePipelineError(
                f"Failed to deliver audio to STT [Session ID: {self._session_id}]: {exc}"
            ) from exc

    async def receive(self) -> AsyncIterator[SpeechResponse]:
        """Process transcript events and yield synthesized audio chunks.

        Iterates the STT transcript stream.  Partial results are silently
        discarded.  Each final transcript triggers one complete dialogue turn:
        the text is sent to the dialogue engine, the spoken response is
        synthesized by TTS, and the resulting audio chunks are yielded
        to the caller.

        Yields:
            ``SpeechResponse`` chunks as they are produced by TTS.

        Raises:
            VoicePipelineError: If transcript processing or synthesis fails
                in a way that cannot be recovered from.
        """
        async for result in self._stt.receive_transcript():
            if result.transcript_type == TranscriptType.PARTIAL:
                logger.info(
                    "Partial transcript received [Session ID: %s].", self._session_id
                )
                continue

            # Only FINAL transcripts reach the dialogue engine
            logger.info("Final transcript received [Session ID: %s].", self._session_id)

            logger.info("Dialogue engine invoked [Session ID: %s].", self._session_id)
            spoken_response, session_ended, final_state = await self._run_dialogue_turn(result)
            if not spoken_response:
                logger.warning(
                    "Dialogue engine returned an empty response [Session ID: %s]. "
                    "Skipping TTS synthesis.",
                    self._session_id,
                )
                continue

            first_chunk = True
            async for chunk in self._synthesize(spoken_response):
                # Tag the first chunk of each turn with the recognized transcript
                # text so the WebSocket manager can relay it to the browser.
                updates: dict = {"transcript": result.transcript}
                if first_chunk:
                    if session_ended and final_state is not None:
                        # Serialize the full medical state so the browser can
                        # display a collected-data summary at the end of intake.
                        updates["session_summary"] = final_state.medical_state.model_dump(
                            mode="json"
                        )
                    chunk = chunk.model_copy(update=updates)
                    first_chunk = False
                logger.info(
                    "Audio returned from TTS [Session ID: %s].", self._session_id
                )
                yield chunk

    async def stop(self) -> None:
        """Close the STT stream and release provider resources.

        Idempotent: safe to call multiple times.

        Raises:
            VoicePipelineError: If resource teardown encounters an error.
        """
        stt_error: Exception | None = None
        tts_error: Exception | None = None

        try:
            await self._stt.close()
        except Exception as exc:
            logger.error(
                "Error closing STT provider [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            stt_error = exc

        try:
            await self._tts.close()
        except Exception as exc:
            logger.error(
                "Error closing TTS provider [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            tts_error = exc

        if stt_error or tts_error:
            raise VoicePipelineError(
                f"Provider teardown failed [Session ID: {self._session_id}]."
            )

        logger.info("VoicePipeline stopped [Session ID: %s].", self._session_id)

    # ------------------------------------------------------------------
    # Private orchestration steps
    # ------------------------------------------------------------------

    async def _run_dialogue_turn(
        self, result: TranscriptionResult
    ) -> Tuple[str, bool, Optional[ConversationState]]:
        """Invoke the dialogue engine with a final transcript and persist state.

        Retrieves the current conversation state, executes one graph turn, and
        persists the updated state.

        Args:
            result: A ``FINAL`` ``TranscriptionResult`` from the STT provider.

        Returns:
            A 3-tuple of:
              - spoken_response: text produced by the dialogue engine (empty on error)
              - session_ended: True when the dialogue graph returned END_SESSION
              - final_state: the persisted ConversationState after this turn (or None on error)

        Raises:
            VoicePipelineError: If the dialogue graph raises an unhandled exception.
        """
        state = self._store.retrieve(self._session_id)
        if state is None:
            logger.error(
                "Conversation state not found for dialogue turn [Session ID: %s] [Component: VoicePipeline]: State is None",
                self._session_id,
            )
            return "", False, None

        message = PatientMessage(
            text=result.transcript,
            timestamp=result.produced_at or datetime.now(timezone.utc),
            language=self._language,
            confidence=result.confidence,
        )

        try:
            new_state, intent, _field, spoken_response = await self._dialogue.execute_turn(
                message=message,
                state=state,
            )
            logger.info("Assistant text generated [Session ID: %s].", self._session_id)
        except Exception as exc:
            logger.error(
                "Dialogue engine turn failed [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise VoicePipelineError(
                f"Dialogue engine turn failed [Session ID: {self._session_id}]: {exc}"
            ) from exc

        persisted_state: Optional[ConversationState] = None
        try:
            persisted_state = self._store.update(new_state)
        except Exception as exc:
            # State persistence failure is non-fatal for the current response but
            # must be logged loudly because future turns will operate on stale state.
            logger.error(
                "Failed to persist conversation state after turn [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )

        session_ended = intent == ActionIntent.END_SESSION
        logger.info(
            "Dialogue turn complete [Session ID: %s]. Intent: %s.",
            self._session_id,
            intent,
        )
        return spoken_response, session_ended, persisted_state

    async def _synthesize(self, text: str) -> AsyncIterator[SpeechResponse]:
        """Send assistant text to TTS and stream the resulting audio.

        Args:
            text: Plain assistant response text to be synthesized.

        Yields:
            ``SpeechResponse`` audio chunks from the TTS provider.

        Raises:
            VoicePipelineError: If speech synthesis fails.
        """
        request = SpeechRequest(
            session_id=self._session_id,
            text=text,
            language=self._language,
        )
        logger.info("Request sent to TTS [Session ID: %s].", self._session_id)

        try:
            async for chunk in self._tts.synthesize(request):
                yield chunk
        except Exception as exc:
            logger.error(
                "TTS synthesis failed [Session ID: %s] [Component: VoicePipeline]: %s",
                self._session_id,
                exc,
                exc_info=True,
            )
            raise VoicePipelineError(
                f"TTS synthesis failed [Session ID: {self._session_id}]: {exc}"
            ) from exc
