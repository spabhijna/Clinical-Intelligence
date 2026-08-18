import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
from deepgram import AsyncDeepgramClient
from src.core.config import settings

async def main():
    client = AsyncDeepgramClient(api_key=settings.DEEPGRAM_API_KEY)
    
    try:
        async with client.listen.v1.connect(
            model="nova-2",
            encoding="linear16",
            sample_rate=16000,
            endpointing="1000",
            language="hi",
        ) as c:
            print("Connected v1 with language and endpointing!")
    except Exception as e:
        print("Failed v1 endpointing:", type(e), e)
        
asyncio.run(main())
