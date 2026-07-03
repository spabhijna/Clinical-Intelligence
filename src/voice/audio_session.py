"""Audio session management for the voice subsystem.

This module defines the ``AudioSession`` class, which represents one active
voice conversation/WebSocket connection. It acts as a state container for
streaming-related metadata and connection lifecycle.

This module MUST NOT contain:
  - Clinical reasoning or conversation history.
  - LLM, STT, or TTS provider calls.
  - Audio processing logic.
"""

import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import WebSocket

from .audio_models import VoiceSessionState, VoiceSessionStatus

logger = logging.getLogger(__name__)


class AudioSession:
    """Represents a single active voice session.

    Manages streaming-related state, connection lifecycle, and metadata.
    """

    def __init__(
        self, session_id: UUID, websocket: WebSocket, language: str = "en"
    ) -> None:
        """Initialise the audio session with connection metadata.

        Args:
            session_id: Unique identifier for this voice session.
            websocket: The active WebSocket connection.
            language: BCP-47 language code negotiated for the session.
        """
        self.session_id: UUID = session_id
        self.websocket: WebSocket = websocket

        now = datetime.now(timezone.utc)
        self.state = VoiceSessionState(
            session_id=session_id,
            status=VoiceSessionStatus.CONNECTING,
            language=language,
            is_speaking=False,
            is_playing=False,
            connected_at=now,
            last_activity_at=now,
            audio_chunks_received=0,
            turns_completed=0,
        )
        logger.info("AudioSession %s created in CONNECTING state.", session_id)

    def start(self) -> None:
        """Transition the session status to ACTIVE."""
        self.state.status = VoiceSessionStatus.ACTIVE
        self.record_activity()
        logger.info(
            "AudioSession %s state transition: CONNECTING → ACTIVE.", self.session_id
        )

    async def close(self) -> None:
        """Close the session, clean up resources, and transition status to CLOSED."""
        if self.state.status == VoiceSessionStatus.CLOSED:
            return

        logger.info(
            "AudioSession %s state transition: ACTIVE → CLOSING.", self.session_id
        )
        self.state.status = VoiceSessionStatus.CLOSING

        # Final transition to CLOSED
        self.state.status = VoiceSessionStatus.CLOSED
        self.record_activity()
        logger.info(
            "AudioSession %s state transition: CLOSING → CLOSED.", self.session_id
        )

    def record_activity(self) -> None:
        """Update the last activity timestamp to the current UTC time."""
        self.state.last_activity_at = datetime.now(timezone.utc)

    def increment_chunks(self) -> None:
        """Increment the count of received audio chunks and record activity."""
        self.state.audio_chunks_received += 1
        self.record_activity()

    def increment_turns(self) -> None:
        """Increment the count of completed turns and record activity."""
        self.state.turns_completed += 1
        self.record_activity()

    def set_speaking(self, is_speaking: bool) -> None:
        """Update the voice activity detection status and record activity.

        Args:
            is_speaking: True if the patient is currently speaking.
        """
        self.state.is_speaking = is_speaking
        self.record_activity()

    def set_playing(self, is_playing: bool) -> None:
        """Update the playback status and record activity.

        Args:
            is_playing: True if assistant audio is currently playing to the client.
        """
        self.state.is_playing = is_playing
        self.record_activity()
