import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
import logging
from src.voice.providers.deepgram_stt import DeepgramSTT
from src.voice.protocols import AudioChunk

logging.basicConfig(level=logging.INFO)

async def main():
    stt = DeepgramSTT(language="hi")
    await stt.connect()
    print("Connected. Sending silence to trigger endpointing...")
    
    # Wait a bit
    await asyncio.sleep(1)
    
    # Send 2 seconds of silence
    silence = b'\x00' * 32000
    chunk = AudioChunk(session_id="test", data=silence)
    await stt.send_audio(chunk)
    
    # Wait for response
    print("Waiting 5 seconds for results...")
    await asyncio.sleep(5)
    
    await stt.close()

asyncio.run(main())
