"""WebSocket Manager for the voice subsystem.

This module owns the network layer of the voice subsystem.

It accepts WebSocket connections, manages the AudioSession lifecycle,
and acts as the bridge between raw binary audio frames and the VoicePipeline.

Responsibilities:
  - Accept and close WebSocket connections.
  - Create and tear down AudioSession instances.
  - Receive binary audio frames from the client.
  - Forward audio frames to the VoicePipeline.
  - Stream synthesized audio chunks back to the client.
  - Detect unexpected disconnects and trigger cleanup.

This module MUST NOT contain:
  - Speech recognition or synthesis logic.
  - Dialogue engine calls.
  - Medical state management.
  - LLM or provider imports.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable, Optional
from uuid import UUID, uuid4

from fastapi import WebSocket, WebSocketDisconnect

from .audio_models import AudioChunk
from .audio_session import AudioSession
from .pipeline import VoicePipeline, VoicePipelineError

logger = logging.getLogger(__name__)

# Type alias for a callable that constructs a VoicePipeline for a given session
PipelineFactory = Callable[[UUID, str], VoicePipeline]


class WebSocketManagerError(Exception):
    """Raised when the WebSocket manager encounters an unrecoverable error."""

    pass


class WebSocketManager:
    """Manages the full WebSocket lifecycle for one voice session.

    Coordinates three concerns:

    1. **Network I/O** — accept binary audio frames; send binary audio chunks.
    2. **Session lifecycle** — create and close ``AudioSession``.
    3. **Pipeline coordination** — forward audio to ``VoicePipeline``; relay
       synthesized responses back over the WebSocket.

    Each WebSocket connection creates one manager instance and one pipeline
    instance.  The manager does not own the pipeline's internal providers;
    it only calls the pipeline's public API.

    Example usage::

        def pipeline_factory(session_id: UUID, language: str) -> VoicePipeline:
            return VoicePipeline(stt=..., tts=..., ...)

        manager = WebSocketManager(pipeline_factory=pipeline_factory)
        await manager.handle(websocket, language="en")
    """

    def __init__(self, pipeline_factory: PipelineFactory) -> None:
        """Initialise the manager with a pipeline factory.

        Args:
            pipeline_factory: A callable that accepts ``(session_id, language)``
                and returns a configured ``VoicePipeline`` instance.  The factory
                is called once per WebSocket connection.
        """
        self._pipeline_factory: PipelineFactory = pipeline_factory

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def handle(self, websocket: WebSocket, language: str = "en") -> None:
        """Handle a single WebSocket voice session from connect to disconnect.

        Accepts the WebSocket, creates the session and pipeline, then runs
        two concurrent tasks — one receiving audio from the client and one
        sending synthesized audio to the client — until the connection closes
        or a fatal error occurs.

        Args:
            websocket: The incoming WebSocket connection to manage.
            language: The BCP-47 language code negotiated for this session.
        """
        session_id = uuid4()
        await websocket.accept()
        logger.info("Client connected [Session ID: %s].", session_id)

        session = AudioSession(
            session_id=session_id,
            websocket=websocket,
            language=language,
        )
        logger.info("Session created [Session ID: %s].", session_id)

        pipeline = self._pipeline_factory(session_id, language)
        logger.info("Pipeline created [Session ID: %s].", session_id)

        try:
            await self._run_session(session, pipeline)
        except Exception as exc:
            logger.error(
                "Unhandled error in WebSocket session [Session ID: %s] [Component: WebSocketManager]: %s",
                session_id,
                exc,
                exc_info=True,
            )
        finally:
            await self._teardown(session, pipeline)

    # ------------------------------------------------------------------
    # Private session orchestration
    # ------------------------------------------------------------------

    async def _run_session(
        self, session: AudioSession, pipeline: VoicePipeline
    ) -> None:
        """Start the pipeline and run audio receive/send tasks concurrently.

        Starts the pipeline's STT stream, transitions the session to ACTIVE,
        and runs two concurrent asyncio tasks until either completes or raises.

        Args:
            session: The ``AudioSession`` for this connection.
            pipeline: The ``VoicePipeline`` that processes audio for this session.

        Raises:
            VoicePipelineError: If the pipeline cannot be started.
            WebSocketDisconnect: If the client disconnects during the session.
        """
        await pipeline.start()
        session.start()

        receive_task = asyncio.create_task(
            self._receive_audio(session, pipeline),
            name=f"recv-{session.session_id}",
        )
        send_task = asyncio.create_task(
            self._send_responses(session, pipeline),
            name=f"send-{session.session_id}",
        )

        try:
            # Run both tasks concurrently; stop when the first one finishes
            done, pending = await asyncio.wait(
                {receive_task, send_task},
                return_when=asyncio.FIRST_COMPLETED,
            )

            # Cancel any still-running task and await its cancellation
            for task in pending:
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

            # Re-raise any exception from a completed task
            for task in done:
                task_exc = task.exception()
                if task_exc is not None:
                    raise task_exc

        except asyncio.CancelledError:
            receive_task.cancel()
            send_task.cancel()
            raise

    async def _receive_audio(
        self, session: AudioSession, pipeline: VoicePipeline
    ) -> None:
        """Receive binary audio frames from the client and forward to the pipeline.

        Reads binary WebSocket frames in a loop.  Each frame is wrapped as an
        ``AudioChunk`` and forwarded to the pipeline's ``send_audio`` method.
        Non-binary or empty frames are ignored with a warning.

        The loop exits cleanly on ``WebSocketDisconnect``.

        Args:
            session: The active ``AudioSession``.
            pipeline: The ``VoicePipeline`` to forward audio to.

        Raises:
            WebSocketDisconnect: When the client closes the connection.
            VoicePipelineError: If audio delivery to the pipeline fails.
        """
        sequence = 0

        while True:
            try:
                raw = await session.websocket.receive()
            except WebSocketDisconnect:
                logger.info(
                    "Client disconnected [Session ID: %s].",
                    session.session_id,
                )
                return

            frame: Optional[bytes] = raw.get("bytes")
            if not frame:
                logger.warning(
                    "Received non-binary or empty WebSocket frame [Session ID: %s]. "
                    "Ignoring.",
                    session.session_id,
                )
                continue

            chunk = AudioChunk(
                data=frame,
                sequence=sequence,
                session_id=session.session_id,
                received_at=datetime.now(timezone.utc),
            )
            sequence += 1

            await pipeline.send_audio(chunk)
            session.increment_chunks()
            logger.info(
                "Received %d bytes [Session ID: %s].", len(frame), session.session_id
            )

    async def _send_responses(
        self, session: AudioSession, pipeline: VoicePipeline
    ) -> None:
        """Receive synthesized audio from the pipeline and send to the client.

        Iterates the pipeline's ``receive()`` async generator.  Each
        ``SpeechResponse`` chunk is sent as a binary WebSocket frame.
        Before the first audio chunk of each turn, a JSON text frame is sent
        containing the transcript text and sample rate so the client can
        display the transcript and decode audio at the correct rate.
        The ``is_final`` flag is used to update the session's playback state
        and turn counter.

        Args:
            session: The active ``AudioSession``.
            pipeline: The ``VoicePipeline`` to receive synthesized audio from.

        Raises:
            VoicePipelineError: If the pipeline's receive stream encounters
                an unrecoverable error.
        """
        import json
        turn_started = False

        async for response in pipeline.receive():
            if response.is_final:
                session.set_playing(is_playing=False)
                session.increment_turns()
                turn_started = False
                logger.debug(
                    "Turn complete, final audio chunk sent [Session ID: %s].",
                    session.session_id,
                )
            else:
                session.set_playing(is_playing=True)
            logger.info(
                "Sending %d bytes of audio response to client [Session ID: %s].",
                len(response.audio_data),
                session.session_id,
            )

            if response.audio_data:
                # Before the first audio chunk of a new turn, send a metadata
                # text frame so the client knows the sample rate and transcript.
                if not turn_started:
                    turn_started = True
                    meta = json.dumps({
                        "type": "turn_start",
                        "sample_rate": response.sample_rate,
                        "transcript": getattr(response, "transcript", ""),
                    })
                    try:
                        await session.websocket.send_text(meta)
                    except Exception:
                        pass  # Non-fatal — best-effort metadata

                    # If this turn ends the session, send the collected data summary.
                    if getattr(response, "session_summary", None):
                        summary_frame = json.dumps({
                            "type": "session_summary",
                            "data": response.session_summary,
                        })
                        try:
                            await session.websocket.send_text(summary_frame)
                        except Exception:
                            pass  # Non-fatal

                try:
                    await session.websocket.send_bytes(response.audio_data)
                except WebSocketDisconnect:
                    logger.info(
                        "Client disconnected [Session ID: %s].",
                        session.session_id,
                    )
                    return
                except Exception as exc:
                    logger.error(
                        "Failed to send audio bytes to client [Session ID: %s] [Component: WebSocketManager]: %s",
                        session.session_id,
                        exc,
                        exc_info=True,
                    )
                    raise

    async def _teardown(self, session: AudioSession, pipeline: VoicePipeline) -> None:
        """Release all resources associated with this session.

        Stops the pipeline (which closes STT and TTS providers) and closes
        the ``AudioSession``.  Both steps run in sequence; errors are logged
        but do not prevent the other step from running.

        Args:
            session: The ``AudioSession`` to close.
            pipeline: The ``VoicePipeline`` to stop.
        """
        logger.info(
            "Tearing down WebSocket session [Session ID: %s].", session.session_id
        )

        try:
            await pipeline.stop()
        except VoicePipelineError as exc:
            logger.error(
                "Pipeline teardown error [Session ID: %s] [Component: WebSocketManager]: %s",
                session.session_id,
                exc,
                exc_info=True,
            )

        try:
            await session.close()
        except Exception as exc:
            logger.error(
                "Session close error [Session ID: %s] [Component: WebSocketManager]: %s",
                session.session_id,
                exc,
                exc_info=True,
            )

        logger.info("Cleanup completed [Session ID: %s].", session.session_id)
