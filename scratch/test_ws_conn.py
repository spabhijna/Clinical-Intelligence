import asyncio
import websockets
import json

async def test_ws():
    uri = "ws://localhost:8000/api/v1/voice/ws?language=kn-IN"
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected!")
            # Wait for 2 seconds to see if it closes
            await asyncio.sleep(2)
            print("Still connected!")
    except Exception as e:
        print(f"Connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_ws())
