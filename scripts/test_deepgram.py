#!/usr/bin/env python3
"""Standalone debugging script to test Deepgram Speech-to-Text streaming.

This script streams a local PCM16 16kHz Mono WAV file to DeepgramSTT,
printing partial and final transcripts to stdout as they arrive.
"""

import asyncio
import os
import sys
import wave
from datetime import datetime, timezone
from uuid import uuid4

# Ensure project root is in python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load dotenv if present
try:
    import dotenv

    dotenv.load_dotenv()
except ImportError:
    pass

from src.voice.audio_models import AudioChunk
from src.voice.providers.deepgram_stt import DeepgramSTT


async def receive_transcripts(stt: DeepgramSTT) -> None:
    """Read transcript events from Deepgram and print them to stdout."""
    try:
        async for result in stt.receive_transcript():
            conf_str = (
                f" [confidence: {result.confidence:.2f}]"
                if result.confidence is not None
                else ""
            )
            print(f"[{result.transcript_type.value}] {result.transcript}{conf_str}")
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        print(f"Error receiving transcripts: {exc}", file=sys.stderr)


async def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/test_deepgram.py <path_to_pcm16_wav_file>")
        sys.exit(1)

    wav_path = sys.argv[1]
    if not os.path.exists(wav_path):
        print(f"Error: File not found: {wav_path}", file=sys.stderr)
        sys.exit(1)

    print("Initializing DeepgramSTT client...")
    try:
        stt = DeepgramSTT()
    except Exception as exc:
        print(f"Initialization failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print("Connecting to Deepgram stream...")
    try:
        await stt.connect()
    except Exception as exc:
        print(f"Connection failed: {exc}", file=sys.stderr)
        sys.exit(1)

    # Start the transcript receiver in the background
    recv_task = asyncio.create_task(receive_transcripts(stt))

    print(f"Streaming audio file: {wav_path}...")
    try:
        with wave.open(wav_path, "rb") as wf:
            channels = wf.getnchannels()
            sample_rate = wf.getframerate()
            sampwidth = wf.getsampwidth()

            print(
                f"WAV format details: {channels} channel(s), {sample_rate}Hz, sample width: {sampwidth} bytes"
            )
            if channels != 1 or sample_rate != 16000 or sampwidth != 2:
                print(
                    "\n[WARNING] Recommended format is 1 channel (mono), 16000Hz, 16-bit (2 bytes sample width).",
                    file=sys.stderr,
                )
                print(
                    "[WARNING] Deepgram may return poor or empty transcripts for other formats.\n",
                    file=sys.stderr,
                )

            # Read in 100ms chunks to simulate real-time streaming
            chunk_duration = 0.1
            frames_per_chunk = int(sample_rate * chunk_duration)

            session_id = uuid4()
            sequence = 0

            while True:
                # Read raw frames (PCM data bytes)
                data = wf.readframes(frames_per_chunk)
                if not data:
                    break

                chunk = AudioChunk(
                    data=data,
                    sequence=sequence,
                    session_id=session_id,
                    received_at=datetime.now(timezone.utc),
                )

                await stt.send_audio(chunk)
                sequence += 1

                # Sleep to maintain real-time streaming rate
                await asyncio.sleep(chunk_duration)

        print("Finished streaming audio file. Waiting for final transcripts...")
        # Give Deepgram a moment to process the tail end of the audio stream
        await asyncio.sleep(2.0)

    except KeyboardInterrupt:
        print("\nStreaming interrupted by user.")
    except Exception as exc:
        print(f"Error during streaming: {exc}", file=sys.stderr)
    finally:
        print("Closing DeepgramSTT stream...")
        try:
            await stt.close()
        except Exception as exc:
            print(f"Error during close: {exc}", file=sys.stderr)

        # Cancel receiver task
        recv_task.cancel()
        try:
            await recv_task
        except asyncio.CancelledError:
            pass

    print("Test run complete.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
