#!/usr/bin/env python3
"""Standalone debugging script to test and validate Sarvam AI Text-to-Speech wrapper.

This script synthesizes speech from plain text, prints logs for received chunks,
and writes a valid PCM16 16kHz Mono WAV file named output_sarvam.wav.
"""

import asyncio
import os
import sys
import wave
from uuid import uuid4

# Ensure project root is in python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load dotenv if present
try:
    import dotenv

    dotenv.load_dotenv()
except ImportError:
    pass

from src.voice.audio_models import SpeechRequest
from src.voice.providers.sarvam_tts import SarvamTTS


async def main() -> None:
    text = "Hello, I am your pre-visit intake assistant. How are you feeling today?"
    if len(sys.argv) > 1:
        text = sys.argv[1]

    print("Initializing SarvamTTS...")
    try:
        tts = SarvamTTS()
    except Exception as exc:
        print(f"Failed to initialize SarvamTTS: {exc}", file=sys.stderr)
        sys.exit(1)

    print("\nStarting synthesis...")
    session_id = uuid4()
    request = SpeechRequest(
        session_id=session_id,
        text=text,
        language="en",
    )

    audio_chunks = []
    total_bytes = 0
    total_chunks = 0

    try:
        async for response in tts.synthesize(request):
            if response.audio_data:
                chunk_len = len(response.audio_data)
                print(f"Received audio chunk: {chunk_len} bytes")
                audio_chunks.append(response.audio_data)
                total_bytes += chunk_len
                total_chunks += 1
            if response.is_final:
                break

        print("\nSynthesis complete.")
        print(f"Total chunks: {total_chunks}")
        print(f"Total bytes: {total_bytes}")

        output_filename = "output_sarvam.wav"
        print(f"\nSaving output to:\n{output_filename}")

        # Combine PCM chunks and write valid WAV file
        full_audio = b"".join(audio_chunks)
        with wave.open(output_filename, "wb") as wf:
            wf.setnchannels(1)  # Mono
            wf.setsampwidth(2)  # 16-bit PCM (2 bytes)
            wf.setframerate(16000)  # 16000 Hz
            wf.writeframes(full_audio)

        # 16kHz PCM16 Mono is 16000 samples/sec * 2 bytes/sample = 32000 bytes/sec
        duration = len(full_audio) / 32000.0

        print("Done.")
        print("\n--- Validation Summary ---")
        print(f"Total Chunks      : {total_chunks}")
        print(f"Total Audio Bytes : {total_bytes}")
        print(f"Audio Duration    : {duration:.2f} seconds")
        print(f"Output Filename   : {output_filename}")

    except Exception as exc:
        print(f"Error during synthesis: {exc}", file=sys.stderr)
    finally:
        print("\nClosing SarvamTTS...")
        try:
            await tts.close()
        except Exception as exc:
            print(f"Error closing SarvamTTS: {exc}", file=sys.stderr)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
