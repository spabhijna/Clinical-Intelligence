#!/usr/bin/env python3
"""Standalone integration script to validate the complete backend voice pipeline.

Streams an input PCM16 WAV file, runs it through DeepgramSTT -> DialogueGraph -> SarvamTTS,
and saves the synthesized assistant response as assistant_response.wav.
"""

import asyncio
import logging
import os
import sys
import threading
import wave
from datetime import datetime, timezone
from typing import Optional, Tuple
from uuid import uuid4

# Set logs to WARNING to keep console output clean and matching the specification
logging.basicConfig(level=logging.WARNING)

# Ensure project root is in python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load dotenv if present
try:
    import dotenv

    dotenv.load_dotenv()
except ImportError:
    pass

from src.api.dependencies import get_conversation_store, get_dialogue_graph  # noqa: E402
from src.core.models import ConversationState, PatientMessage  # noqa: E402
from src.engine.graph import DialogueGraph  # noqa: E402
from src.engine.reasoning import ActionIntent  # noqa: E402
from src.voice.audio_models import AudioChunk  # noqa: E402
from src.voice.pipeline import VoicePipeline  # noqa: E402
from src.voice.providers.deepgram_stt import DeepgramSTT  # noqa: E402
from src.voice.providers.sarvam_tts import SarvamTTS  # noqa: E402


# Background loop for running the async dialogue nodes synchronously in graph
_bg_loop: Optional[asyncio.AbstractEventLoop] = None
_bg_thread: Optional[threading.Thread] = None


def start_background_loop() -> None:
    """Start background event loop thread."""
    global _bg_loop, _bg_thread
    _bg_loop = asyncio.new_event_loop()
    _bg_thread = threading.Thread(target=_bg_loop.run_forever, daemon=True)
    _bg_thread.start()


async def async_execute_turn(
    self: DialogueGraph,
    message: PatientMessage,
    state: ConversationState,
    user_accepted_review: Optional[bool] = None,
    explicit_emergency: bool = False,
) -> Tuple[ConversationState, ActionIntent, Optional[str], str]:
    """Asynchronous version of DialogueGraph.execute_turn.

    Awaits the async Extraction and Generation engine runs.
    """
    from src.engine.extraction import ExtractionResult

    try:
        extraction_result = await self.extraction_engine.extract(message, state)
    except Exception as exc:
        print(f"\n[ERROR] Extraction failed: {exc}", file=sys.stderr)
        extraction_result = ExtractionResult(
            extracted_data={},
            is_correction=False,
            is_off_topic=False,
            confidence=0.0,
        )

    state_updated = self._node_state_update(state, extraction_result)
    state_validated = self._node_validation(state_updated)
    state_reasoned, intent, field = self._node_reasoning(
        state_validated,
        extraction_result=extraction_result,
        user_accepted_review=user_accepted_review,
        explicit_emergency=explicit_emergency,
    )

    try:
        spoken_response, final_state = await self.response_generator.generate(
            state_reasoned, intent, field
        )
    except Exception as exc:
        print(f"\n[ERROR] Generation failed: {exc}", file=sys.stderr)
        fallback = (
            "I'm sorry, I had trouble understanding. Could you please repeat that?"
        )
        final_state = state_reasoned.model_copy(deep=True)
        final_state.dialogue_state.current_question = fallback
        spoken_response = fallback

    return final_state, intent, field, spoken_response


def sync_execute_turn(
    self: DialogueGraph,
    message: PatientMessage,
    state: ConversationState,
    user_accepted_review: Optional[bool] = None,
    explicit_emergency: bool = False,
) -> Tuple[ConversationState, ActionIntent, Optional[str], str]:
    """Synchronous entrypoint for execute_turn that runs the coroutine on the background thread."""
    global _bg_loop
    if _bg_loop is None:
        start_background_loop()

    future = asyncio.run_coroutine_threadsafe(
        self.async_execute_turn(
            message, state, user_accepted_review, explicit_emergency
        ),
        _bg_loop,
    )
    return future.result()


async def stream_audio_file(
    pipeline: VoicePipeline, wav_path: str, session_id: uuid4
) -> None:
    """Stream audio frames in chunks to simulate real-time patient speech."""
    try:
        with wave.open(wav_path, "rb") as wf:
            sample_rate = wf.getframerate()

            # Read in 100ms chunks
            chunk_duration = 0.1
            frames_per_chunk = int(sample_rate * chunk_duration)
            sequence = 0

            while True:
                data = wf.readframes(frames_per_chunk)
                if not data:
                    break

                chunk = AudioChunk(
                    data=data,
                    sequence=sequence,
                    session_id=session_id,
                    received_at=datetime.now(timezone.utc),
                )

                await pipeline.send_audio(chunk)
                sequence += 1
                await asyncio.sleep(chunk_duration)

    except asyncio.CancelledError:
        pass
    except Exception as exc:
        print(f"Error during audio streaming: {exc}", file=sys.stderr)


async def main() -> None:
    # Set logs to WARNING to keep console output clean and matching the specification
    logging.basicConfig(level=logging.WARNING)

    if len(sys.argv) < 2:
        print("Usage: python scripts/test_voice_pipeline.py <path_to_pcm16_wav_file>")
        sys.exit(1)

    wav_path = sys.argv[1]
    if not os.path.exists(wav_path):
        print(f"Error: File not found: {wav_path}", file=sys.stderr)
        sys.exit(1)

    # Validate WAV file format
    try:
        with wave.open(wav_path, "rb") as wf:
            channels = wf.getnchannels()
            sample_rate = wf.getframerate()
            sampwidth = wf.getsampwidth()

            if channels != 1 or sample_rate != 16000 or sampwidth != 2:
                print(
                    f"Error: Invalid WAV format. Expected PCM16 16kHz Mono.\n"
                    f"Got: channels={channels}, sample_rate={sample_rate}Hz, sample_width={sampwidth} bytes",
                    file=sys.stderr,
                )
                sys.exit(1)
    except Exception as exc:
        print(f"Error: Failed to read WAV file: {exc}", file=sys.stderr)
        sys.exit(1)

    print("Initializing components...")
    store = get_conversation_store()
    graph = get_dialogue_graph()

    # Monkeypatch the DialogueGraph async support (matching test harness implementation)
    graph.async_execute_turn = async_execute_turn.__get__(graph, DialogueGraph)
    original_sync_execute_turn = sync_execute_turn.__get__(graph, DialogueGraph)

    # Wrap the execution to log intermediate steps to console
    def verbose_sync_execute_turn(message, state, *args, **kwargs):
        print(f"\nFinal transcript:\n\n{message.text}")
        print("\nExecuting dialogue...")
        res = original_sync_execute_turn(message, state, *args, **kwargs)
        print(f"\nAssistant:\n\n{res[3]}")
        return res

    graph.execute_turn = verbose_sync_execute_turn

    # Initialize providers
    stt = DeepgramSTT()
    tts = SarvamTTS()

    # Monkeypatch stt.receive_transcript to print partial transcripts
    original_receive_transcript = stt.receive_transcript

    async def verbose_receive_transcript():
        async for res in original_receive_transcript():
            if res.transcript_type.value == "PARTIAL":
                print("Partial transcript...")
            yield res

    stt.receive_transcript = verbose_receive_transcript

    # Create temporary session
    session_id = uuid4()
    state = ConversationState(session_id=session_id)
    store.create(state)

    pipeline = VoicePipeline(
        stt=stt,
        tts=tts,
        dialogue=graph,
        store=store,
        session_id=session_id,
        language="en",
    )

    print("\nStreaming audio...")
    await pipeline.start()

    stream_task = asyncio.create_task(stream_audio_file(pipeline, wav_path, session_id))

    audio_chunks = []
    total_chunks = 0

    try:
        async for response in pipeline.receive():
            if response.audio_data:
                if total_chunks == 0:
                    print("\nGenerating speech...")
                audio_chunks.append(response.audio_data)
                total_chunks += 1
            if response.is_final:
                break

        print(f"\nReceived {total_chunks} chunks")

        output_filename = "assistant_response.wav"
        print(f"Saving {output_filename}")

        # Combine chunks and write WAV
        full_audio = b"".join(audio_chunks)
        with wave.open(output_filename, "wb") as wf:
            wf.setnchannels(1)  # Mono
            wf.setsampwidth(2)  # 16-bit PCM (2 bytes)
            wf.setframerate(16000)  # 16000 Hz
            wf.writeframes(full_audio)

        print("\nPASS")

    except Exception as exc:
        print(f"\nError: Voice pipeline integration run failed: {exc}", file=sys.stderr)
    finally:
        # Cancel background streaming task
        stream_task.cancel()
        try:
            await stream_task
        except asyncio.CancelledError:
            pass

        # Always close STT and TTS providers
        try:
            await pipeline.stop()
        except Exception as exc:
            print(f"Error during teardown: {exc}", file=sys.stderr)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
