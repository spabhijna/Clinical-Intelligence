import asyncio
from deepgram import AsyncDeepgramClient
import os

api_key = os.environ.get("DEEPGRAM_API_KEY", "")

async def main():
    client = AsyncDeepgramClient(api_key=api_key)
    
    print("Testing with request_options (language=hi)...")
    try:
        # We must use contextlib or aenter
        connection = client.listen.v2.connect(
            model="nova-2",
            encoding="linear16",
            sample_rate=16000,
            request_options={"additional_query_parameters": {"language": "hi"}}
        )
        async for c in connection:
            print("Connected with request_options")
            await c.close()
            break
    except Exception as e:
        print("Failed request_options:", e)

    print("Testing with language_hint='hi'...")
    try:
        connection = client.listen.v2.connect(
            model="nova-2",
            encoding="linear16",
            sample_rate=16000,
            language_hint="hi"
        )
        async for c in connection:
            print("Connected with language_hint")
            await c.close()
            break
    except Exception as e:
        print("Failed language_hint:", e)

asyncio.run(main())
