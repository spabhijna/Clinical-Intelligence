import asyncio
from deepgram import AsyncDeepgramClient
import os

api_key = os.environ.get("DEEPGRAM_API_KEY", "")

async def main():
    client = AsyncDeepgramClient(api_key=api_key)
    
    print("Testing with request_options (language=hi)...")
    try:
        async with client.listen.v2.connect(
            model="nova-2",
            encoding="linear16",
            sample_rate=16000,
            request_options={"additional_query_parameters": {"language": "hi"}}
        ) as c:
            print("Connected with request_options")
    except Exception as e:
        print("Failed request_options:", e)

    print("Testing with language_hint='hi'...")
    try:
        async with client.listen.v2.connect(
            model="nova-2",
            encoding="linear16",
            sample_rate=16000,
            language_hint="hi"
        ) as c:
            print("Connected with language_hint")
    except Exception as e:
        print("Failed language_hint:", e)
        
    print("Testing without language...")
    try:
        async with client.listen.v2.connect(
            model="nova-2",
            encoding="linear16",
            sample_rate=16000
        ) as c:
            print("Connected without language")
    except Exception as e:
        print("Failed without language:", e)

asyncio.run(main())
