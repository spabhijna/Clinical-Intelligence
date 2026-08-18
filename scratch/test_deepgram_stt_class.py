import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
import logging
from src.voice.providers.deepgram_stt import DeepgramSTT

logging.basicConfig(level=logging.INFO)

async def main():
    stt = DeepgramSTT(language="hi")
    print("Testing connect...")
    try:
        await stt.connect()
        print("Connected successfully!")
    except Exception as e:
        print("Failed to connect:", type(e), e)
    
    # Try closing safely
    try:
        await stt.close()
    except:
        pass

asyncio.run(main())
